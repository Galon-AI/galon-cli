# Galon CLI

**Your AI deploys for you — and so does your terminal.** Put a site online on Galon Cloud from the command line: sign in once in the browser, no key to copy.

```bash
pip install galon
galon login              # opens the browser: sign in to Galon, choose the project, Allow
galon deploy ./dist      # a static folder (index.html at its root) to a private preview
```

Signing in from a server or over SSH? `galon login --no-browser` prints the link; open it on any device, then paste back the address the browser ends on.

## Install

| Channel | Command | Status |
|---|---|---|
| PyPI (Python 3.9+) | `pip install galon` | available |
| npm (standalone binary, no Python needed) | `npm install -g @galon-ai/cli` | available |
| Homebrew (macOS, Linux) | `brew install galon-ai/tap/galon` | available |
| winget (Windows) | `winget install GalonAI.Galon` | coming soon |

Standalone binaries are built for Linux (x64, arm64), macOS (Apple silicon, Intel) and Windows (x64). Each archive on
the [releases page](https://github.com/Galon-AI/galon-cli/releases) comes with its `.sha256`.

Without installing anything: `npx @galon-ai/cli deploy ./dist` (sign in first with `npx @galon-ai/cli login`).

`galon deploy` uploads the folder, runs the deploy steps and prints the preview address. The preview is private: open it from the console (**Deploy › Visit**) or with a share link made there.

## More commands

```bash
galon projects                       # the project and environment you are signed in to
galon status djy_...                 # a deploy and its steps
galon deploy list                    # recent preview deploys
galon deploy logs djy_... --follow   # build log
galon promote djy_... --yes          # a verified preview becomes production (live project)
galon rollback --yes                 # production goes back to the previous release
galon storage put bkt_... ./video.mp4   # up to 5 GiB, with a progress bar; run it again to resume
galon upgrade                        # is a newer galon available where this one was installed from?
galon --json deploy list             # raw JSON, for scripts
galon logout
```

## Every Galon service, from the terminal

The CLI covers the whole Galon API, not only deploys. Each service has its own command group, with one subcommand per
API action: `compute`, `backend` (alias `databases`), `functions`, `mail`, `mail-pro`, `geo`, `search`, `ai`,
`platform`, plus `deploy`, `domains` and `storage`.

```bash
galon actions                            # every API action, with its command
galon actions --service compute          # only one service
galon compute --help                     # the commands of a service
galon compute list-compute-flavors       # machine sizes
galon compute quote-compute-instance ... # price a machine before creating it
galon compute create-compute-instance ...
galon compute list-compute-instances
galon ssh vm_...                         # open SSH on a machine (the command the API gives)
galon backend --help                     # hosted PostgreSQL databases
galon functions --help                   # serverless functions
galon call list_buckets                  # run any action by its name (alias: galon api)
```

`galon call <action>` runs the same actions an AI assistant runs through MCP, with the same permissions and the same
approvals: a paid, destructive, public or production action asks a person to approve it.

`galon link` writes `.galon/project.json` in the current folder: the folder is tied to the signed-in project, so a
person or an AI working in that folder always acts on the right project. `galon whoami` shows the project and
environment in use.

`galon storage put` sends a file of up to 256 MiB in one request, and a larger one (up to 5 GiB) in 64 MiB parts.
The SHA-256 of the whole file is announced before any byte is sent and checked by Galon at the end. If the upload is
interrupted, run the same command again: the parts already received are kept and only the missing ones are sent.

`galon upgrade` asks only the channel that installed this copy (PyPI, npm, the Homebrew tap, or GitHub releases for a
downloaded binary), so it never announces a version you cannot install yet.

On a server or in CI, use a key instead of the browser: `export GALON_API_KEY=gln_test_...` then `galon login --with-key` (the key is read from the environment or typed, never echoed, stored with mode 0600).

## With an AI assistant

The same actions are available to Claude, ChatGPT, Cursor, VS Code and other MCP clients through the [Galon MCP server](https://github.com/Galon-AI/galon-mcp): `https://api.galon.ai/v1/mcp`.

Python 3.9 or later, standard library only. Licence: MIT. Contact: contact@galon.ai. [galon.ai](https://galon.ai)

