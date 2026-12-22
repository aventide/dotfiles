#!/usr/bin/env bash
# Superwhisper dictation for Bazzite GNOME, processed locally (Offline mode).
# Optionally binds a dictation key through a GNOME custom shortcut, and silences
# other apps' microphones while dictating.
set -euo pipefail
# AppImage terminals can export GSETTINGS_BACKEND=keyfile; GNOME reads dconf.
# Homebrew's gsettings has no dconf module and silently falls back to memory,
# and its python3 lacks PyGObject, so system tools come first. Superwhisper's
# installer writes GNOME settings with both, so it inherits these too.
export GSETTINGS_BACKEND=dconf
export PATH="/usr/bin:$PATH"
usage='Usage: bash bazzite/scripts/setup-superwhisper.sh [--check] [--key KEY] [--mic-privacy]'
check_only=false
mic_privacy=false
key=
while (($#)); do
    case $1 in
        --check) check_only=true ;;
        --mic-privacy) mic_privacy=true ;;
        --key) [[ $# -ge 2 && -n $2 ]] || { echo "$usage" >&2; exit 1; }; key=$2; shift ;;
        *) echo "$usage" >&2; exit 1 ;;
    esac
    shift
done
[[ $EUID != 0 ]] || { echo 'Run in your desktop session as your regular user.' >&2; exit 1; }
. /etc/os-release
[[ ${ID:-} == bazzite && ${XDG_SESSION_TYPE:-} == wayland && ":${XDG_CURRENT_DESKTOP:-}:" == *:GNOME:* ]] || {
    echo 'This setup currently supports Bazzite GNOME on Wayland only.' >&2; exit 1;
}
for tool in curl tar zstd sha256sum /usr/bin/gsettings systemctl /usr/bin/python3; do
    command -v "$tool" >/dev/null || { echo "Missing prerequisite: $tool" >&2; exit 1; }
done
if [[ -n $key ]]; then
    # A GNOME accelerator: optional <Modifier>s, then one key name.
    accelerator='^(<(Control|Alt|Shift|Super)>)*[A-Za-z0-9_]+$'
    [[ $key =~ $accelerator ]] || {
        echo "Not a GNOME key name: $key (examples: F19, <Control><Alt>d)" >&2; exit 1;
    }
    case $key in
        F1[3-8]|F2[0-3]) echo "$key arrives as a media key in GNOME's keymap; use F19 or F24." >&2; exit 1 ;;
    esac
fi
if "$mic_privacy"; then
    for tool in /usr/bin/pw-dump /usr/bin/pw-cli; do
        [[ -x $tool ]] || { echo "Missing prerequisite: $tool" >&2; exit 1; }
    done
fi
script_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bazzite_dir=$(CDPATH= cd -- "$script_dir/.." && pwd)
sw=$HOME/.local/bin/superwhisper
launcher=$HOME/.local/bin/sw-dictate
launcher_source=$bazzite_dir/config/superwhisper/sw-dictate
privacy_name=sw-mic-privacy
privacy_helper=$HOME/.local/bin/$privacy_name
privacy_unit=$HOME/.config/systemd/user/$privacy_name.service
privacy_source=$bazzite_dir/config/superwhisper/$privacy_name
media=org.gnome.settings-daemon.plugins.media-keys
custom_root=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings
extension=superwhisper@superwhisper.com
models=(cohere-transcription cleanup vocabulary)

strv() { /usr/bin/python3 -c 'import ast,sys; v=sys.argv[1]; v=v[4:] if v.startswith("@as ") else v; print("\n".join(ast.literal_eval(v)))' "$1"; }
strv_append() { /usr/bin/python3 -c 'import ast,sys; v=sys.argv[1]; v=v[4:] if v.startswith("@as ") else v; l=ast.literal_eval(v); l.append(sys.argv[2]); print(repr(l))' "$1" "$2"; }
model_states() {
    "$sw" models show | /usr/bin/python3 -c '
import json, sys
d = json.load(sys.stdin)
by_id = {m["id"]: m for m in d["models"]}
parts = [d["processing"]]
for name in sys.argv[1:]:
    m = by_id[name]
    parts.append("%s=%s:%d/%dMiB" % (name, m["download"]["state"], m["partialBytes"] >> 20, m["sizeBytes"] >> 20))
print(" ".join(parts))
' "${models[@]}"
}

# Preflight the shortcut before changing anything: reuse our own entry (the
# one running the launcher) and refuse a key another shortcut already uses.
shortcut_path=
if [[ -n $key ]]; then
    while IFS= read -r path; do
        [[ -n $path ]] || continue
        schema="$media.custom-keybinding:$path"
        command=$(gsettings get "$schema" command)
        binding=$(gsettings get "$schema" binding)
        if [[ $command == "'$launcher'" ]]; then
            shortcut_path=$path
        elif [[ $binding == "'$key'" ]]; then
            echo "$key is already bound to $(gsettings get "$schema" name) ($path); free it first." >&2
            exit 1
        fi
    done < <(strv "$(gsettings get "$media" custom-keybindings)")
    shortcut_path=${shortcut_path:-$custom_root/superwhisper-dictation/}
fi

if "$check_only"; then
    if [[ -x $sw ]]; then
        echo "Installed: Superwhisper $(cat "$HOME/.local/share/superwhisper/app/current/VERSION" 2>/dev/null || echo '(unknown version)')"
        echo "Processing and models: $(model_states)"
    else
        echo 'Would install Superwhisper per-user, skipping its sudo package step.'
    fi
    echo "Would download Offline models (${models[*]}, about 2.1 GB), select Offline, and turn off error reporting and audio saving."
    [[ -z $key ]] || echo "Would bind $key to $launcher at $shortcut_path."
    if "$mic_privacy"; then
        if cmp -s "$privacy_source" "$privacy_helper" && cmp -s "$privacy_source.service" "$privacy_unit"; then
            echo "Mic privacy: installed and current; service is $(systemctl --user is-enabled "$privacy_name" 2>/dev/null || true), $(systemctl --user is-active "$privacy_name" 2>/dev/null || true)."
        else
            echo "Would install $privacy_helper and $privacy_unit."
        fi
        echo "Would enable and start $privacy_name.service."
    fi
    echo 'Check only: no installs, downloads, settings changes, or sudo.'
    exit 0
fi

if [[ ! -x $sw ]]; then
    temp_dir=$(mktemp -d)
    trap 'rm -rf "$temp_dir"' EXIT
    curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location --max-time 60 \
        https://tux.superwhisper.com/install.sh -o "$temp_dir/install.sh"
    # The vendor installer verifies the release checksum and installs under
    # ~/.local. Its package step runs `sudo dnf install`, which cannot work on
    # Bazzite's image; the runtime libraries it wants already ship in the image.
    SW_SKIP_PACKAGES=1 sh "$temp_dir/install.sh"
fi
"$sw" doctor >/dev/null 2>&1 || echo "superwhisper doctor reported problems; run '$sw doctor' to see them." >&2

# Nothing leaves the machine: no crash reports, and keep dictation text only.
"$sw" general set errorLoggingEnabled false >/dev/null
"$sw" general set linux.saveRecordingAudio false >/dev/null

# Offline models download in the background service. Its downloads can pause
# on a slow connection, so wait and re-request any model not downloading.
deadline=$((SECONDS + 3 * 3600))
last_report=0
while :; do
    states=$(model_states)
    pending=false busy=false
    for model in "${models[@]}"; do
        state=$(sed -n "s/.* $model=\([a-z]*\):.*/\1/p" <<<"$states")
        [[ $state == installed ]] && continue
        pending=true
        [[ $state == downloading ]] && busy=true
    done
    "$pending" || break
    if ! "$busy"; then
        for model in "${models[@]}"; do
            [[ $states == *" $model=installed:"* ]] || "$sw" models download "$model" >/dev/null
        done
    fi
    ((SECONDS < deadline)) || { echo 'Model downloads did not finish in 3 hours; rerun this script to resume.' >&2; exit 1; }
    if ((SECONDS - last_report >= 60)); then echo "Downloading: ${states#* }"; last_report=$SECONDS; fi
    sleep 10
done
"$sw" models select offline >/dev/null
[[ $(model_states) == offline* ]] || { echo 'Superwhisper did not switch to Offline; check: superwhisper models show' >&2; exit 1; }
echo 'Superwhisper processes dictation locally (Offline).'

if [[ -n $key ]]; then
    # GNOME's GlobalShortcuts approval for Superwhisper's own shortcuts proved
    # unreliable and cleared custom shortcuts on the same key, so a bare F-key
    # Superwhisper holds itself is moved to Ctrl+Alt+Space (it insists on one).
    own=$("$sw" shortcuts show | /usr/bin/python3 -c 'import json,sys; s=json.load(sys.stdin)["shortcuts"]; print(s["toggle"], s["hold"])')
    if [[ " $own " == *" $key "* ]]; then
        "$sw" shortcuts set toggle 'Ctrl+Alt+Space' >/dev/null
        "$sw" shortcuts set hold none >/dev/null
    fi
    install -D -m 0755 "$launcher_source" "$launcher"
    schema="$media.custom-keybinding:$shortcut_path"
    gsettings set "$schema" name "'Superwhisper dictation'"
    gsettings set "$schema" command "'$launcher'"
    gsettings set "$schema" binding "'$key'"
    paths=$(gsettings get "$media" custom-keybindings)
    strv "$paths" | grep -qxF "$shortcut_path" || gsettings set "$media" custom-keybindings "$(strv_append "$paths" "$shortcut_path")"
    echo "$key starts and stops dictation."
fi

if "$mic_privacy"; then
    changed=false
    cmp -s "$privacy_source" "$privacy_helper" && cmp -s "$privacy_source.service" "$privacy_unit" || changed=true
    install -D -m 0755 "$privacy_source" "$privacy_helper"
    install -D -m 0644 "$privacy_source.service" "$privacy_unit"
    systemctl --user daemon-reload
    systemctl --user enable "$privacy_name.service"
    if "$changed"; then
        systemctl --user restart "$privacy_name.service"
    else
        systemctl --user start "$privacy_name.service"
    fi
    echo "Other apps' microphones are silenced while Superwhisper records."
fi

# The installer enables its Shell extension (recording pill, top-bar menu);
# make sure that reached dconf rather than a keyfile backend.
enabled=$(gsettings get org.gnome.shell enabled-extensions)
strv "$enabled" | grep -qxF "$extension" || gsettings set org.gnome.shell enabled-extensions "$(strv_append "$enabled" "$extension")"
echo "Log out and back in once to load Superwhisper's GNOME extension."
echo 'On the first dictation, allow Superwhisper to "control input devices" so it can paste.'
