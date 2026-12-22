# Manifest reference

Each `packages/<app>/manifest.yaml` defines an app `name` and one or more `variants`.

## Top-level vs variants

Fields placed at the top level are **shared** by every variant. A variant can override any field.

```yaml
name: psst
url: https://github.com/example/psst
license: MIT
variants:
  bin:     # pkgname = psst-bin
  git:     # pkgname = psst-git
```

## Reserved variant keys

These keys produce **no suffix** (`pkgname` equals `name`):

| Key | Intended use |
|---|---|
| `base` | Compiled from a release tarball (default) |
| `stable` | Alias for `base` |
| `release` | Alias for `base` |

## Variant relations (`provides` / `conflicts`)

By default, variants of the same app are treated as interchangeable alternatives. The generator automatically injects:

| Field | Value |
|---|---|
| `provides` | `name` |
| `conflicts` | `name`, every sibling variant `pkgname`, and every `docs.externalAur` entry |

For independent products sharing a manifest, set `providesBase: false` at the top level and declare `provides` / `conflicts` manually per variant.

## `docs:` metadata

Repository-only metadata used to generate `README.md` (ignored during `PKGBUILD` generation):

```yaml
docs:
  description: "One-line summary shown in README.md"  # optional, defaults to pkgdesc
  externalAur:                                        # existing AUR packages we do not maintain
    - foo-git
```

## `pkgdesc` auto-suffix

`scripts/manage.py` appends a suffix automatically when `pkgdesc` doesn't already end with `)`:

| `pkgname` suffix | Appended text |
|---|---|
| `-bin` | `(precompiled binary)` |
| `-git` | `(git version)` |
| `-appimage` | `(AppImage)` |
