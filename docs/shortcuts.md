# Declarative shortcuts

`scripts/manage.py` supports two optional shorthand blocks to keep `manifest.yaml` concise and error-free.

## `github:` (auto-generated `versionChecker`)

Instead of writing a raw `curl | jq` command, use `github:`:

```yaml
variants:
  bin:
    pkgver: "0"
    github:
      repo: owner/repo       # or shorthand: github: owner/repo
      prerelease: false      # optional, default: false
      tagPrefix: "v"         # optional, default: "v" (set "" for no prefix)
  rc-bin:
    pkgver: "0"
    github:
      repo: owner/repo
      prerelease: true
```

Behavior:
- Filters out drafts (`.draft == false`).
- Filters by `.prerelease == false` or `true`.
- Strips `tagPrefix` if set.
- Converts hyphens to underscores (`gsub("-"; "_")`) for Arch `pkgver` compatibility.
- If an explicit `versionChecker` is also present, it always takes precedence.

## `desktop:` (auto-generated `.desktop` entry)

Instead of writing `.desktop` files manually inside `package:`, declare a `desktop:` block:

```yaml
desktop:
  filename: aurora.desktop   # optional, defaults to <base-name>.desktop
  Type: Application
  Name: Aurora
  GenericName: Steam client
  Comment: Unofficial Steam client written in Rust
  Exec: aurora
  Icon: aurora
  Terminal: false            # booleans become true/false
  Categories: [Game]         # lists become Game;
  StartupWMClass: SteamInRust
```

Behavior:
- Emits a safe `printf '%s\n' ... | install -Dm644 /dev/stdin "${pkgdir}/usr/share/applications/<filename>"` block inside `package()` (never a heredoc).
- Properly quotes every line.
- Can be placed at the top level (shared by all variants) or inside a specific variant.
