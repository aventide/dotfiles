# Bazzite setup

Run commands from the repository root in a terminal belonging to your regular
desktop user. Individual installers request sudo when required.

## Setup order

1. [Install CLI packages](#cli-packages).
2. Apply the [shared Zsh, SPQR, and Zellij setup](../shared/README.md).
3. Install Ghostty separately and [verify its Zellij launcher](docs/ghostty.md)
   before relying on a desktop launch.
4. Follow the [keyboard guide](docs/keyboard.md) for keyd prerequisites,
   device selection, Command-key remapping, and repeat settings.
5. For a new native Vicinae installation, [install desktop apps](#desktop-apps)
   and reboot if a deployment was staged. An existing user-local Vicinae
   installation can proceed directly to the next step.
6. [Configure Vicinae](docs/vicinae.md) after verifying the keyboard remap,
   so its Ctrl+Space shortcut corresponds to physical Command+Space.
7. Optionally [authenticate rbw](#rbw-authentication) for your own vault.
8. Optionally [set up Superwhisper](docs/superwhisper.md) for local
   dictation, with a [dictation key](docs/keyboard.md#dictation-key-on-a-keychron)
   on the Keychron.

Vicinae setup supports GNOME on Wayland. Keyboard repeat supports GNOME and
KDE Plasma 6 on Wayland; the keyboard guide explains the remapping scope.

## CLI packages

With Homebrew already installed:

```sh
brew bundle --file=bazzite/packages/Brewfile
```

This includes the [shared CLI packages](../shared/packages/Brewfile) and adds
`rbw`. It does not install Ghostty or keyd, apply configs, or change your
login shell. Ghostty uses a separate Linux installation; keyd requires host
installation as described in the keyboard guide.

## Desktop apps

`bazzite/packages/bazzite-desktop-app.txt` tracks native desktop RPMs separately
from the CLI Brewfile. It lists `vicinae` and `helium-browser-bin`. Entries must be RPM
package names available from the enabled host repositories, not Flatpak IDs,
Homebrew formulas, URLs, or shell commands.

[Vicinae's installation documentation](https://docs.vicinae.com/install/linux)
recommends the Terra RPM on Bazzite. Terra is a third-party Fedora repository,
not Homebrew and not a separate application sandbox. Bazzite already ships
its repository configuration. The installer enables only the `[terra]` entry
in `/etc/yum.repos.d/terra.repo`, retaining signature checks and other sections.
It keeps the first original repository config at
`/etc/yum.repos.d/terra.repo.before-dotfiles-desktop-apps`.

```sh
bash bazzite/scripts/install-apps.sh --check
bash bazzite/scripts/install-apps.sh
```

The desktop installer needs sudo for the repository flag and `rpm-ostree`
request. `--check` is read-only and does not use sudo or download anything.
Repeated runs skip installed RPMs and use `--idempotent` for pending requests.
A new deployment generally needs a reboot; the script never reboots or uses
`--apply-live` automatically. Reboot when instructed, then continue with
[Vicinae setup](docs/vicinae.md).
Native RPMs are updated through the normal Bazzite deployment/update process.

[Terra's Helium package](https://github.com/terrapkg/packages/tree/frawhide/anda/apps/helium-browser-bin)
includes its desktop launcher and browser icon for a fresh setup. Install it
with the desktop installer above and reboot if a new deployment was staged.
Installing the package does not change the default browser.

To remove a deliberately layered package, use `sudo rpm-ostree uninstall NAME`
and reboot; do not use this for packages built into the base image. See the
[Vicinae guide](docs/vicinae.md#verification-and-rollback) before undoing its
integration or restoring the Terra repository configuration.

## rbw authentication

The shared CLI Brewfile includes `rbw`, the unofficial Bitwarden CLI. Authentication
is configured locally after installation; never put vault
credentials in this repo. For the official US Bitwarden cloud, leave server
URLs unset to use the correct built-in defaults. After setting your email,
run `rbw register` before `rbw login`: [rbw requires per-device registration](https://github.com/doy/rbw#usage)
with a [personal API key](https://bitwarden.com/help/personal-api-key/) to avoid
Bitwarden's bot detection. A plain login before registration may fail with
HTTP 400. Enter the client ID and secret only in the local interactive
prompts, not shell arguments, repo files, or chat. EU/self-hosted vaults need
their corresponding API and identity URLs instead of the US defaults.

[Vicinae setup](docs/vicinae.md#bitwarden-unlock) selects GNOME's graphical
password prompt for a fresh or default `rbw` configuration. If you installed
`rbw` later, rerun the setup or follow the manual steps in that guide.

## Script entry points

| Script under `bazzite/scripts/` | Purpose | Read-only check |
| --- | --- | --- |
| `install-apps.sh` | Request the listed native desktop RPMs | `--check` |
| `apply-keyboard-remap.sh` | Apply keyd, Ghostty bindings, and the GNOME fullscreen shortcut | `--check` |
| `apply-keyboard-repeat.sh` | Apply the held-key repeat settings | None; applies immediately |
| `setup-vicinae.sh` | Apply Vicinae preferences and desktop integration | `--check` |
| `setup-superwhisper.sh` | Install Superwhisper for local dictation; `--key` binds a key, `--mic-privacy` silences other apps' mics while dictating | `--check` |

Scripts resolve their config and package files relative to their own location.
The Python helper in `scripts/lib/` is called by Vicinae setup.

## Verification for repo changes

The Vicinae settings helper and the Superwhisper mic privacy helper have
isolated tests that never contact live GNOME, systemd, audio, or vault
services:

```sh
/usr/bin/python3 -B -m unittest discover -s bazzite/scripts/tests -v
```

Shell syntax can also be checked without applying settings:

```sh
bash -n bazzite/scripts/install-apps.sh
bash -n bazzite/scripts/apply-keyboard-remap.sh
bash -n bazzite/scripts/setup-vicinae.sh
bash -n bazzite/scripts/setup-superwhisper.sh
sh -n bazzite/scripts/apply-keyboard-repeat.sh
```

These checks do not exercise a full fresh-machine installation. Use each
guide's verification steps after actually applying that part of the setup.
