# dotfiles

Personal environment configuration for macOS and Bazzite Linux. Start with
your platform's guide; it includes the shared setup in the appropriate order.

- [Bazzite setup](bazzite/README.md)
- [macOS setup](macos/README.md)
- [Shared Zsh, SPQR, Zellij, Claude Code, and agent setup](shared/README.md)

Run documented commands from the repository root unless stated otherwise.
Homebrew must already be installed. Cloning the repo does not apply settings.

## Organization

```text
dotfiles/
├── README.md
├── AGENTS.md
├── CLAUDE.md
├── shared/
│   ├── README.md
│   ├── packages/Brewfile
│   ├── agents/AGENTS.md
│   ├── claude/settings.json
│   ├── scripts/ticktick-mcp.sh
│   ├── zsh/
│   │   ├── .zshrc
│   │   └── themes/SPQR.zsh-theme
│   └── zellij/config.kdl
├── bazzite/
│   ├── README.md
│   ├── packages/
│   │   ├── Brewfile
│   │   └── bazzite-desktop-app.txt
│   ├── config/
│   │   ├── ghostty/config
│   │   ├── keyd/keychron-link.conf
│   │   ├── superwhisper/
│   │   │   ├── sw-dictate
│   │   │   ├── sw-mic-privacy
│   │   │   └── sw-mic-privacy.service
│   │   ├── udev/50-keychron.rules
│   │   └── vicinae/settings.json
│   ├── scripts/
│   │   ├── install-apps.sh
│   │   ├── apply-keyboard-remap.sh
│   │   ├── apply-keyboard-repeat.sh
│   │   ├── setup-vicinae.sh
│   │   ├── setup-superwhisper.sh
│   │   ├── lib/vicinae-settings.py
│   │   └── tests/
│   │       ├── test_sw_mic_privacy.py
│   │       └── test_vicinae_settings.py
│   └── docs/
│       ├── ghostty.md
│       ├── keyboard.md
│       ├── superwhisper.md
│       └── vicinae.md
└── macos/
    ├── README.md
    └── packages/Brewfile
```

Choose the platform first, then the kind of file:

- `packages/` lists software to install and keeps each package manager separate.
- `config/` contains platform-specific application and device settings.
- `scripts/` contains commands that install packages or apply settings;
  `lib/` holds internal helpers and `tests/` holds isolated checks.
- `docs/` explains prerequisites, verification, troubleshooting, and rollback.

`shared/` holds settings and CLI packages used on both platforms. Both
platform Brewfiles include `shared/packages/Brewfile`. Shared config paths
remain stable so an existing `~/.zshrc` symlink keeps working.

Add platform folders only when they have actual content. Keep machine-specific
overrides local, such as `~/.zshrc.local`; never commit credentials, private
keys, vault data, caches, session state, or config backups. Package manifests
and config files are applied separately; the directory layout does not merge
or install them automatically.

## Keeping this current

The scripts and guides record what worked when they were last applied; the
software they install keeps changing. Whoever sets up a machine from this
repo, a person or an agent, should treat them as a starting point rather
than as guaranteed current:

1. Run the script's `--check` mode first, where it has one, and read its guide.
2. Compare the installers, package names, settings, and URLs it relies on
   against the vendor's current documentation and the machine's actual
   versions.
3. If something has changed, update the script and its guide together, in
   the same commit, and note the versions you verified against in the guide.
   Don't silently work around a stale step.
4. Ask before anything that uses sudo, layers packages, or changes the system
   beyond what a `--check` described.
