# Building and distributing the Galon CLI

One source, `python/src/galon/` (standard library only), four install channels.

| Channel | What is installed | Built by |
|---|---|---|
| `pip install galon` | the Python package (SDK + CLI), run by the user's Python 3.9+ | `publish.yml` (PyPI, Trusted Publishing) |
| `npm install -g @galon-ai/cli` | a standalone binary (no Python needed) | `release.yml` |
| `brew install galon-ai/tap/galon` | the same standalone binary | `release.yml` writes the formula |
| `winget install GalonAI.Galon` | the same `galon.exe`, portable zip | `release.yml` writes the manifests |

## Standalone binaries

PyInstaller `--onefile`, from `packaging/galon.spec` (entry point `packaging/entry.py` = `galon.terminal:main`), built
natively on GitHub-hosted runners:

| Target | Runner |
|---|---|
| `linux-x64` | `ubuntu-22.04` (glibc 2.35 or later on the user's machine) |
| `linux-arm64` | `ubuntu-22.04-arm` |
| `darwin-x64` | `macos-15-intel` |
| `darwin-arm64` | `macos-15` |
| `win32-x64` | `windows-2022` |

`macos-13` and `macos-14` are retired on GitHub-hosted runners: jobs that ask for them are cancelled with
"configuration not supported".

The CLI loads `galon_connexion.py`, `galon_commandes.py` and `galon_catalogue.py` by path, next to `cli_complete.py`.
The spec therefore ships them as source files inside `galon/` and also lists them as hidden imports, so the
standard-library modules they import are bundled too.

Local build (Linux):

```bash
python3 -m venv /tmp/pyi && /tmp/pyi/bin/pip install "pyinstaller==6.11.1"
/tmp/pyi/bin/python -m PyInstaller --clean --noconfirm --distpath dist --workpath /tmp/pyi-work packaging/galon.spec
./dist/galon --version
```

## `release.yml`

- **Triggers:** a `vX.Y.Z` tag push, or run by hand (`workflow_dispatch`) with `publish` (default `false`).
- **Publishes only from a tag ref**, on the tag push or by hand on that tag with `publish = true`. Run it by hand on a
  branch, or with `publish = false`, to build and test everything without publishing anything.
- **Version:** read from `python/pyproject.toml`. The job fails if `VERSION` in `cli_complete.py` or `_http.py`
  differs, or if the tag is not `v<version>`. PyPI, GitHub, npm, Homebrew and winget all carry the same version.
- **Jobs:**
  1. `build`: one binary per target, smoke test on its own runner (`--version`, `--help`, `status` exit code 3 when
     not signed in, `deploy <folder>` exit code 3 when not signed in, `doctor --offline`, completion for every shell, `mcp`, `actions`). Then the archive (`.tar.gz`, or
     `.zip` on Windows) and its `.sha256`.
  2. `npm-pack`: the five `@galon-ai/cli-<target>` packages and `@galon-ai/cli`, as tarballs.
  3. `npm-smoke`: on each runner, `packaging/npm_smoke.py` lays out `node_modules/` from the tarballs and runs the
     `@galon-ai/cli` launcher with Node. Python does the extraction, not `tar`, so Windows paths behave like the others.
  4. `distribution-files`: the Homebrew formula and the winget manifests, with the real sha256 (artifact
     `distribution-files`).
  5. `github-release` (publish only): archives, `.sha256` files and `SHA256SUMS` attached to the release.
  6. `npm-publish` (publish only): platform packages first, then `@galon-ai/cli`, by npm trusted publishing (OIDC,
     environment `npm`, no token), with Node 22.23.4 and npm 11.21.2 pinned (trusted publishing needs Node 22.14.0
     and npm 11.5.1 or later). The job refuses to run if any npm token is set. `--provenance`: then the job checks
     that each of the 6 packages of this version has a SLSA provenance attestation on the registry. A version that
     is already published is skipped, so the job can be re-run.
  7. `registry-npm` (publish only, 5 runners): `packaging/registry_npm_check.js` installs `@galon-ai/cli@<version>`
     from the public registry with no Python on `PATH` (`npm install -g`, the `galon` shim, `npx`), checks
     `galon upgrade` (channel npm) and `npm audit signatures`.
  8. `registry-pip` (publish only, 5 runners): waits for the version on PyPI (published by `publish.yml` on the same
     tag), then `pip install galon==<version>` in a fresh virtual environment, and `galon upgrade` (channel pip).

  A failure in 7 or 8 fails the release run: the version is published but does not install somewhere. The fix is a
  new patch version (an npm or PyPI version cannot be replaced); meanwhile `npm dist-tag` can point `latest` back.

## npm

`@galon-ai/cli` (it installs the `galon` command) is a small Node launcher (`npm/galon/bin/galon.js`, Node 18+) with **no install script**. It runs the binary of
the platform package that npm installed through `optionalDependencies` (`npm/platform/package.json`, fields `os` and
`cpu`). This is the pattern esbuild uses. Nothing is downloaded at run time, and it works where install scripts are
disabled.

## `galon upgrade`

It asks only the channel that installed this copy, so it never announces a version that channel cannot install yet:

| Installed by | Detected from | Latest version read from |
|---|---|---|
| pip | not a standalone binary | `https://pypi.org/pypi/galon/json` |
| npm | binary under `node_modules/@galon-ai/cli-<target>/` | `https://registry.npmjs.org/@galon-ai/cli/latest` |
| Homebrew | binary under `Cellar/galon/` | `version` of `Formula/galon.rb` in `Galon-AI/homebrew-tap` |
| anything else (archive, winget) | any other standalone binary | GitHub latest release, only if it has this machine's archive |

## Homebrew and winget

Neither is published automatically.

- **Homebrew:** copy `homebrew-tap/Formula/galon.rb` from the `distribution-files` artifact into the
  `Galon-AI/homebrew-tap` repository.
- **winget:** submit `winget/manifests/g/GalonAI/Galon/<version>/` as a pull request to `microsoft/winget-pkgs`, after
  `winget validate` on Windows.

## Signing

The binaries are not signed with a developer certificate.

- **macOS:** the binaries carry PyInstaller's ad-hoc signature, which Apple silicon requires. They are not notarised.
  Files installed by npm or by a Homebrew formula are not quarantined, so Gatekeeper does not block them. An archive
  downloaded with a browser is quarantined, and Gatekeeper blocks it until the user allows it.
- **Windows:** `galon.exe` is unsigned, so SmartScreen and some antivirus tools may warn about it, especially for a new
  binary with no reputation yet.
