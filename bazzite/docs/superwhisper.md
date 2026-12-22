# Superwhisper

[Superwhisper](https://superwhisper.com/linux) dictation, set up to process
speech locally on the GPU (Offline mode) on the free tier. Nothing is sent to
Superwhisper's cloud once setup finishes. Superwhisper is not an RPM, Flatpak,
or Homebrew package, so it is not in a package list; this guide is the step
that installs it.

Last verified 2026-12-22 with Superwhisper 1.5.0 on Bazzite 45, GNOME 51.2,
PipeWire 1.6.12, WirePlumber 0.5.18.
Superwhisper for Linux launched in November 2026 and changes quickly; see
[Keeping this current](../../README.md#keeping-this-current) before relying
on an older verification.

## Install and configure

Run from a logged-in Bazzite GNOME Wayland session, not through sudo:

```sh
bash bazzite/scripts/setup-superwhisper.sh --check
bash bazzite/scripts/setup-superwhisper.sh
# Or also bind a dictation key; see "Dictation key" below:
bash bazzite/scripts/setup-superwhisper.sh --key F19
# Or silence other apps' microphones while dictating; see "Mic privacy" below:
bash bazzite/scripts/setup-superwhisper.sh --mic-privacy
```

`--check` reports the installed version, processing mode, and model state
without installing, downloading, or changing settings. The normal run:

1. Installs Superwhisper per-user under `~/.local/share/superwhisper` with
   Superwhisper's own installer (it verifies the release checksum), unless
   `~/.local/bin/superwhisper` already exists. The installer's package step
   runs `sudo dnf install`, which cannot work on Bazzite's image, so it is
   skipped with `SW_SKIP_PACKAGES=1`. The runtime libraries it wants are
   already in the image; the optional `gtk4-layer-shell`, `wtype`, and
   `minisign` are not needed on GNOME.
2. Turns off error reporting and saving dictation audio. History keeps text
   only; Superwhisper still keeps the audio of a failed dictation so it can
   be retried.
3. Downloads the Offline models (Cohere Transcribe 2, S1 Mini cleanup,
   acoustic vocabulary; about 2.1 GB) and selects Offline. Superwhisper
   starts in Cloud mode, so do not dictate anything private before this
   finishes. Downloads come from Superwhisper's servers and can be slow or
   pause; the script re-requests paused models and gives up after three
   hours. Rerunning resumes.
4. Makes sure Superwhisper's GNOME Shell extension (recording pill and
   top-bar menu) is enabled in dconf.

Superwhisper's installer also adds a user systemd service, an update timer
that checks for new versions every six hours, a launcher entry, and a
`~/.local/bin` PATH line for shells that lack one; the shared `.zshrc`
already has it. It also links a Superwhisper skill into `~/.claude/skills`
that documents its CLI.

Afterwards, log out and back in once to load the extension. On the first
dictation GNOME asks to let Superwhisper "control input devices"; allow it,
since that is how it pastes.

Both the script and Superwhisper's installer write GNOME settings. The
script forces `GSETTINGS_BACKEND=dconf` and puts `/usr/bin` first on PATH:
Homebrew's `gsettings` has no dconf module and silently writes to memory,
and Homebrew's `python3` lacks PyGObject.

## Dictation key

Without `--key`, Superwhisper keeps its own default shortcuts. Its GNOME
route asks for approval through GNOME's GlobalShortcuts dialog, which proved
unreliable here: approvals were lost when the service restarted, and
custom shortcuts on the same key were cleared while it was requesting them.

`--key KEY` binds a GNOME custom shortcut named `Superwhisper dictation` to
`~/.local/bin/sw-dictate` (from `bazzite/config/superwhisper/`), which runs
`superwhisper record`. Press once to start, again to stop; GNOME custom
shortcuts see key-down only, so this is not hold-to-talk. `KEY` uses GNOME
accelerator syntax, such as `F19` or `<Control><Alt>d`. The script refuses a
key another custom shortcut already uses, reuses its own entry on reruns,
and moves Superwhisper's own shortcut to Ctrl+Alt+Space if it held the same
key.

Avoid F13–F18 and F20–F23. GNOME's keymap turns them into media keys
(`XF86Tools`, `XF86Launch5`–`XF86Launch9`, `XF86AudioMicMute`, touchpad
keys), so a shortcut on the plain F-key never fires; the script rejects
them. F19 and F24 arrive as themselves. To put F19 on a programmable
keyboard, see [Dictation key on a Keychron](keyboard.md#dictation-key-on-a-keychron).

## Mic privacy

`--mic-privacy` lets you dictate during a call without the call hearing it.
It installs `~/.local/bin/sw-mic-privacy` and a user service that, while
Superwhisper is recording, silences every other app's microphone stream and
restores it when recording stops, before the text is delivered. It covers
every way of starting a dictation and needs no per-app setup. It combines
with `--key` and `--check`, and is safe to rerun; setup without it neither
installs nor removes it.

> [!WARNING]
> The service reacts to a dictation starting, so other apps still get the
> first 30-60 ms, enough for the start of a syllable. Pause briefly after
> starting. Discord's mute icon does not change, and proves nothing either
> way. Recordings you mean to make in other apps are silenced too.

How it works:

- State comes from `superwhisper status --bar --follow`, not from whether
  Superwhisper's microphone is open. If that connection is lost or says
  something unknown, streams stay silenced until the state is known again or
  the Superwhisper process is confirmed gone.
- `pw-dump --monitor` lists streams, native PipeWire and PulseAudio alike.
  Superwhisper's own is recognized by its process ancestry, never by name
  alone. A stream that resembles it but cannot be verified is left alone,
  with a warning in the journal.
- Streams are silenced with PipeWire's `softMute`, not
  `pactl set-source-output-mute`. WirePlumber saves the ordinary mute per
  application name and applies it to later streams: an app that closed its
  stream mid-dictation would come back muted, and muting any `pw-record`
  client also muted Superwhisper, which records through `pw-record`.
- Streams you muted yourself are never written to. PipeWire obeys the last
  volume or mute change, so the helper silences a stream again after any
  change to it; each change can leak about 20 ms.
- Stream serial numbers, and nothing else, are kept in
  `$XDG_RUNTIME_DIR/sw-mic-privacy/` so that a restarted helper can restore
  them. Stopping the service restores streams at once, even mid-dictation.

Coverage:

| Source of audio in the other app | Silenced |
| --- | --- |
| Microphone, through PipeWire or PulseAudio, including Flatpaks | Yes |
| Virtual microphone, such as noise suppression | Yes, in the app using it |
| Hardware loopback inputs, such as the EVO4's | Yes; they can carry the mic |
| Speaker monitor, or another app's output (screen share audio) | No |
| Microphone played back through speakers, then captured as a monitor | No |
| JACK clients, or programs opening the ALSA device directly | No |

Verified with synthetic audio and disposable native and PulseAudio
recorders: silence during dictation, 30-60 ms at the start (measured to the
nearest 10 ms), silence for a stream opened mid-dictation, an unaffected
monitor recorder, ten rapid repeats, cancellation, a killed helper, and a
service stop. Starting through `sw-dictate` was checked by stream state only.
Not yet checked: a real Discord call, a browser or OBS, the native shortcut
and Superwhisper's own window, unplugging a microphone, and restarting
PipeWire. To check an app, join a private test call from a second device, or
use the app's own mic test, and dictate.

Silencing streams in `sw-dictate` before it starts Superwhisper could remove
the leak at the start, but only for that key, not for the native shortcut or
the window. It is not done.

```sh
systemctl --user status sw-mic-privacy.service
journalctl --user -u sw-mic-privacy.service
```

If an app stays silent after dictation, restart its call or recording, or
clear every stream by hand:

```sh
~/.local/bin/sw-mic-privacy --restore
```

To turn it off, and to remove it:

```sh
systemctl --user disable --now sw-mic-privacy.service
rm ~/.local/bin/sw-mic-privacy ~/.config/systemd/user/sw-mic-privacy.service
systemctl --user daemon-reload
```

## Verify

```sh
superwhisper status       # ready: true; workers.asr_backend: vulkan
superwhisper models show  # processing: offline
superwhisper history list --limit 1
```

The last dictation's metadata names `Cohere Transcribe 2` and `S1 Mini`;
cloud dictations name `S1-Voice` and `S1-Language`. If the key stops
working, check that its binding is still set:

```sh
dconf dump /org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ | grep -B2 -A2 sw-dictate
```

## Roll back

```sh
~/.local/share/superwhisper/app/current/uninstall.sh
```

This removes the application but keeps preferences, history, and models. Delete `~/.local/share/superwhisper` and
`~/.config/superwhisper` to remove those as well. Remove the
`Superwhisper dictation` shortcut in GNOME Keyboard settings and delete
`~/.local/bin/sw-dictate`. Turn off [mic privacy](#mic-privacy) if it was
installed. Disable the extension with
`gnome-extensions disable superwhisper@superwhisper.com` if it remains.

Return to the [Bazzite setup guide](../README.md).
