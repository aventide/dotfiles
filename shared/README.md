# Shared environment

These settings and CLI packages are used by both macOS and Bazzite.
Follow your [platform guide](../README.md) first, then apply the configs below
from the repository root.

## CLI packages

`shared/packages/Brewfile` contains git, GitHub CLI (`gh`), zsh, zellij,
zoxide, fzf, ripgrep, fd, jq, yazi, Neovim (`nvim`), FFmpeg, `rbw` (the
unofficial Bitwarden CLI), Codex CLI (the `codex` cask), and Claude Code (the
`claude-code@latest` cask). Both platform Brewfiles include this list.
To install only the shared tools, with Homebrew already installed:

```sh
brew bundle --file=shared/packages/Brewfile
```

These are desired-package lists, not exact version locks. Homebrew installs
currently available versions, and formula support can differ by platform.
The command does not remove unlisted packages, install Oh My Zsh, or change
your login shell.

The Zellij config includes the embedded SPQR theme, keybindings, and built-in
plugin aliases. No separate theme file or external plugins are required.
It was originally used with Zellij 0.42.2; check compatibility with the
version installed by Homebrew.

## Install Zellij config

From the repository root, after installing Zellij, back up an existing config
(skip the `mv` if there is none), then symlink it:

```sh
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/zellij"
mv "${XDG_CONFIG_HOME:-$HOME/.config}/zellij/config.kdl" "${XDG_CONFIG_HOME:-$HOME/.config}/zellij/config.kdl.before-dotfiles"
ln -s "$PWD/shared/zellij/config.kdl" "${XDG_CONFIG_HOME:-$HOME/.config}/zellij/config.kdl"
```

Keep the checkout in place; `git pull` then updates the live config.
Start a fresh Zellij session after installation.

Clipboard copying uses the terminal's OSC 52 support, with no OS-specific
clipboard command enabled. If copying fails, check terminal support before
adding a platform-specific command such as `pbcopy`, `wl-copy`, or `xclip`.


## Install Claude Code settings

`shared/claude/settings.json` is the user-level Claude Code config. It turns
off attribution: no `Co-Authored-By` trailer on commits and no "Generated with
Claude Code" line in pull request descriptions. `attribution` is the current
setting; `includeCoAuthoredBy` covers older Claude Code versions.

From the repository root, back up an existing file (skip the `mv` if there
is none), then symlink it:

```sh
mkdir -p ~/.claude
mv ~/.claude/settings.json ~/.claude/settings.json.before-dotfiles
ln -s "$PWD/shared/claude/settings.json" ~/.claude/settings.json
```

Any keys only in the backup, such as a chosen model or theme, are dropped;
re-add them through Claude Code if you want them. Claude Code writes its own
changes to this file (for example via `/model`, `/config`, or permission
prompts), so with the symlink those edits appear in `git status`. Review them
before committing, and keep machine-specific choices out of the repo. It
applies to every project on the machine; a repository's
`.claude/settings.json` can still override it. Start a new Claude Code session
to pick it up.

## Install the TickTick MCP server

`shared/scripts/ticktick-mcp.sh` starts a pinned version of the community
[TickTick MCP server](https://github.com/alexarevalo9/ticktick-mcp-server)
for Claude Code. It reads credentials from Bitwarden through `rbw` each time it
starts, so no TickTick secrets live in this repo or in `~/.claude.json`. It
needs Node.js (`npx`) and a logged-in `rbw` (see the
[Bazzite rbw notes](../bazzite/README.md#rbw-authentication); registration and
login work the same way on macOS).

One-time, for all machines:

1. Register an app at <https://developer.ticktick.com/manage> with redirect URL
   `http://localhost:8000/callback`.
2. In a terminal, export `TICKTICK_CLIENT_ID` and `TICKTICK_CLIENT_SECRET`, then
   run `npx @alexarevalo.ai/mcp-server-ticktick@1.2.0 ticktick-auth` and log in.
3. In Bitwarden, create a login item named `TickTick API`: username = Client
   ID, password = Client Secret, and a hidden custom field `access_token` =
   the token from step 2.

On each machine, from the repository root:

```sh
claude mcp add ticktick --scope user -- "$PWD/shared/scripts/ticktick-mcp.sh"
```

The server can only start while `rbw` is unlocked. On macOS, run
`rbw config set pinentry pinentry-mac` so a locked vault prompts with a
password dialog. On Bazzite, [Vicinae setup selects GNOME pinentry](../bazzite/docs/vicinae.md#bitwarden-unlock).
If the server shows as failed in `/mcp`, run `rbw unlock` and reconnect.
Raising `rbw config set lock_timeout` reduces prompts.

The access token expires every 180 days. Repeat step 2, update the
`access_token` field in Bitwarden, and run `rbw sync`; every machine picks it
up on the next start. To upgrade the server, change the pinned version in the
script after reviewing the release.

## Install global agent instructions

`shared/agents/AGENTS.md` holds user-level instructions for every project,
shared by Claude Code and Codex. Both tools read the same file through
symlinks, so edits land in the repo immediately.

From the repository root, after checking that neither destination exists
(back up and move aside any that do):

```sh
mkdir -p ~/.claude ~/.codex
ln -s "$PWD/shared/agents/AGENTS.md" ~/.claude/CLAUDE.md
ln -s "$PWD/shared/agents/AGENTS.md" ~/.codex/AGENTS.md
```

Start a new session in either tool to pick it up. Keep the checkout in place.
This repository is public, so keep the file to general preferences.
Project-specific instructions belong in each project's own `AGENTS.md` or
`CLAUDE.md`, and skills live in the separate `agent-skills` repository.
Codex's `~/.codex/config.toml` is not tracked: it holds machine-specific
project trust paths and Codex rewrites it.

## Install zsh configuration

`shared/zsh/.zshrc` is a shared interactive-shell config for macOS and Linux.
It enables the git plugin and SPQR theme through Oh My Zsh, persistent history
(50,000 entries), shared history between local sessions, your existing aliases,
fzf keybindings, and zoxide when installed. NVM, Fabric, and Zellij auto-start
are not included. Homebrew is discovered using standard macOS/Linux paths. On
macOS it is always moved ahead of `/usr/bin`, even if an installer already added
it to PATH; on Linux it is added only when missing, keeping the distro's
ordering. `~/.local/bin` comes before Homebrew.

Install Oh My Zsh separately, normally at `~/.oh-my-zsh`, and use a font with
Powerline glyphs (such as a Nerd Font). A custom Oh My Zsh installation can be
selected by exporting `ZSH` before starting the shell.

From the repository root, back up an existing `~/.zshrc`, then symlink the config:

```sh
# Run this only when ~/.zshrc exists; choose an unused backup name.
mv ~/.zshrc ~/.zshrc.before-dotfiles
ln -s "$PWD/shared/zsh/.zshrc" "$HOME/.zshrc"
```

If there is no existing `.zshrc`, skip the `mv` command. Keep the checkout in
place and open a new zsh session. No active shell files are changed just by
cloning the repo or installing its packages.

The config resolves the symlink to locate the adjacent `themes/` directory,
so the SPQR theme needs no separate copy. Do not copy `.zshrc` out of the repo
on its own. If SPQR is absent, it selects Oh My Zsh's bundled `agnoster` theme.
If Oh My Zsh itself is absent, it uses a basic zsh prompt and completion instead.
Both SPQR and agnoster need Powerline glyphs for their intended appearance.
The SPQR file is an exact copy of the original active theme; its glyph setup
uses the `en_US.UTF-8` locale, which should be available on the target machine.

fzf 0.48.0 or newer provides Ctrl-R (history search), Ctrl-T (file selection),
and Alt-C (directory navigation). The config uses `fzf --zsh`, not the older
`~/.fzf.zsh` integration. Missing fzf or zoxide is simply skipped.

History is saved locally at `~/.zsh_history`, never in the repo. History sharing
is between sessions on the same machine, not between computers. Commands
starting with a space are excluded from saved history, but this is not a
security mechanism for secrets. The `gc` alias deliberately means
`git checkout`, overriding the git plugin's `git commit` alias.

Optional machine-specific overrides can live in `~/.zshrc.local`, which is
loaded last and is not part of this repository. No platform override files
are required yet.
