# galon — the Galon Cloud SDK for Python

Prepaid cloud services for apps and AI agents, with spending caps the server enforces: Mail, AI, Geo,
Search, Storage, Backend, Compute, Deploy, Domains and Functions behind one API key.
Standard library only, Python 3.9+. Includes the `galon` command line and the `galon-mcp` server.

Documentation: https://cloud.galon.ai/cloud/docs · API reference (OpenAPI): https://cloud.galon.ai/cloud/docs/openapi.json

```bash
pip install galon
export GALON_API_KEY="gln_test_..."   # a test key from https://cloud.galon.ai/cloud/keys
```

```python
from galon import Galon

galon = Galon()  # reads GALON_API_KEY (and GALON_PROJECT_ID, GALON_BASE_URL when set)

# Mail
sent = galon.emails.send(
    {"from": "hello@your-domain.com", "to": "ana@example.com", "subject": "Welcome",
     "html": "<p>Welcome aboard</p>"},
    idempotency_key="signup-42-welcome",
)

# Geo
place = galon.geo.geocode_address({"q": "10 Downing Street, London", "country": "GB"})
```

Only the services open to your project answer; the others return `404` or `403` with an error code.
Call `galon.tools.get()` to see what your key can use.

## Services

| Service | Client | Notes |
|---|---|---|
| Mail | `emails`, `batch`, `domains`, `templates`, `suppressions`, `webhooks`, `received_emails`, `receiving_domains` | Transactional email from your own domain |
| AI | `ai` | Chat completions and embeddings. Any OpenAI-compatible (Chat Completions) client also works: set its base URL to `https://api.galon.ai/v1/ai` and use your Galon key as the API key |
| Geo | `geo` | Geocoding, reverse geocoding, places, autocomplete, routes, distance matrix, isochrones, basemap style |
| Search | `search`, `search_indexes` | Page scraping, site maps and crawls; full-text indexes, documents and queries |
| Storage | `buckets`, `uploads`, `objects`, `storage` | Buckets and objects through the Galon API (upload, commit, versions, signed links). There is no S3 endpoint today |
| Backend | `backend` | Hosted Postgres databases and migrations |
| Compute | `compute` | Virtual machines: flavors, images, SSH keys, quotes, instances |
| Deploy | `deployments`, `previews`, `deploy`, `production` | Preview deploys (from a repository or an archive), logs, production |
| Domains | `domain_names`, `jobs` | Owned domains, quotes and orders; availability checks run as jobs |
| Functions | `functions` | Upload a source, deploy, follow the job |
| Account | `tools`, `costs`, `metering`, `limits`, `estimates`, `preparations` | What the key can do, spend, usage and caps |

Every namespace method is one served route: JSON in, JSON out. `sdks/spec/routes.json` and
`sdks/spec/services.json` list them all, generated from the published OpenAPI contract and the MCP
tool catalogue.

## Behaviour

- An `Idempotency-Key` on every mutation (pass `idempotency_key=...` to make retries safe), reused by retries.
- Retries on 429 (honouring `Retry-After`), 5xx and network errors, with a growing delay.
- Typed errors: `GalonValidationError`, `GalonAuthenticationError`, `GalonPermissionError`,
  `GalonNotFoundError`, `GalonConflictError`, `GalonRateLimitError`, `GalonServerError`,
  `GalonConnectionError`; each carries `status`, `code` and the API's `next_action` when present.
- The key never appears in `repr()`, logs or exceptions.

## Webhooks

```python
import os
from galon import verify_webhook

event = verify_webhook(raw_body, request.headers, secret=os.environ["GALON_WEBHOOK_SECRET"])
```

## Command line

`pip install galon` installs the `galon` command (without Python: `npm install -g @galon-ai/cli`, or
`npx @galon-ai/cli deploy ./dist`). Sign in once in the browser, no key to copy:

```bash
galon login                 # opens the browser: sign in to Galon, choose the project, Allow
galon deploy ./dist         # a static folder (index.html at its root) to a private preview
galon status djy_...        # a deploy and its steps
galon deploy list           # recent preview deploys
galon deploy logs djy_... --follow
galon promote djy_... --yes # a verified preview becomes production (live project)
galon rollback --yes
galon --json deploy list    # raw JSON, for scripts
galon logout
```

On a server or in CI, use a key instead of the browser: `export GALON_API_KEY=gln_test_...` then
`galon login --with-key` (never echoed, stored with mode 0600). A key on the command line is refused.
Exit codes are stable: `galon --help` lists them (3 means not signed in).

The SDK commands use the key of `GALON_API_KEY` and print JSON:

```bash
galon capabilities          # tools allowed by its scopes
galon emails send --from hello@your-domain.com --to ana@example.com --subject Hi --text "Hello" \
  --idempotency-key signup-42
galon deploy status
galon costs status
```

Their exit codes: 0 success, 1 API error, 2 usage error or no key, 3 capability not published.
In Python, `galon.cli.main` is the SDK command line and `galon.terminal.main` the `galon` command.

## MCP

For AI assistants, prefer the remote Galon MCP server: `https://api.galon.ai/v1/mcp` (sign in with
Galon, no key to copy). Setup for each client: https://cloud.galon.ai/mcp.md.

This package also ships `galon-mcp`, a local stdio server for email tools (`uvx --from galon galon-mcp`),
which reads `GALON_API_KEY` from its environment. `send_email` asks the human to confirm before
anything is sent; `GALON_MCP_READ_ONLY=1` removes it.

## Development

```bash
cd tests && python3 -m unittest discover   # fake transport, no network
```

Licence: MIT. Security reports: see SECURITY.md in the repository.
