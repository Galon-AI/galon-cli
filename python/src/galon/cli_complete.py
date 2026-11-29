#!/usr/bin/env python3
"""galon — deploy, store files, manage domain names and read usage on Galon Cloud from a terminal.

One file, Python 3.9+ standard library only. It calls the public Galon REST API with your API key, exactly like
your code or the Galon MCP server would: it has no rights of its own.

    galon login                         # paste the key once; it is stored 0600 and never printed
    galon projects                      # the project and environment of the key
    galon deploy start --repository acme/site --commit <sha> --installation ins_... --domain site.example --follow
    galon deploy ./dist                 # a static site folder (index.html at its root) to a preview, no repository
    galon deploy ./app                  # an app folder (requirements.txt, Procfile...) where apps are served
    galon status djy_...                # a deploy, or a job id
    galon deploy list                   # recent preview deploys of the key's project
    galon deploy logs djy_... --follow  # build log, live until the build ends
    galon logs rti_...                  # runtime log of a server-rendered site
    galon env pull --file .env.local    # variable names; values of PUBLIC variables only, never a secret
    galon promote djy_... --yes         # a verified preview becomes production (live key)
    galon rollback --yes                # production goes back to the previous release (live key)
    galon domains check acme.com
    galon storage put bkt_... ./dist/index.html
    galon --json storage usage          # raw API JSON, for scripts

Exit codes (stable): see EXIT below and `galon --help`.
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import ipaddress
import json
import os
import re
import stat
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

VERSION = "1.0.3"
KEY_ENV = "GALON_API_KEY"
#: CI: an EXISTING sign-in token (the CLI never creates a key), sent as is; it wins over the stored sign-in.
TOKEN_ENV = "GALON_TOKEN"
_TOKEN_FORM = re.compile(r"^[A-Za-z0-9._~+/=-]{16,4096}$")
BASE_ENV = "GALON_API_BASE"
CONFIG_ENV = "GALON_CONFIG_DIR"
DEFAULT_BASE = "https://api.galon.ai"
CREDENTIALS = "credentials.json"
KEY_FORM = re.compile(r"^gln_(test|live)_[A-Za-z0-9_-]{43}$")
KEY_LIKE = re.compile(r"gln_(?:test|live)_")
TIMEOUT_S = 30
MAX_UPLOAD_BYTES = 5 * 1024 ** 3
#: `galon storage put`: one PUT up to SINGLE_PUT_BYTES (or the project's `single_upload_bytes`), parts above it
#: (POST/GET/PUT/POST on the capability: /multipart, /parts, /parts/{n}, /complete). The part size and the number of
#: parts are the ones the platform answers when the multipart upload is opened; these are only the defaults.
SINGLE_PUT_BYTES = 256 * 1024 ** 2
PART_BYTES = 64 * 1024 ** 2
PARTS_MAX = 10000
#: A capability lasts 5 minutes at most: it is renewed (begin replayed with the SAME Idempotency-Key: same upload,
#: parts already received are kept) when less than this is left, or when the platform says it has expired.
CAPABILITY_MARGIN_S = 60
PART_ATTEMPTS = 5
#: Answers of the upload address that mean « this capability is no longer valid »: renew it, then retry.
_RENEW_STATUSES = (401, 403, 410)
MAX_PREVIEW_S = 7 * 24 * 3600
#: `galon deploy ./folder` : the archive the API accepts (POST /v1/deploy/archives), and what is left out of it.
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_SITE_FILES = 512
SKIPPED_DIRS = frozenset({".git", ".hg", ".svn", "__pycache__", ".venv"})   # a Python app ships its source, not its venv
SKIPPED_FILES = frozenset({".DS_Store", "Thumbs.db"})
#: `galon deploy ./app` : the root files that make a folder a server app (= galon_deploy_archive.MARQUEURS_SERVEUR).
SERVER_PROJECT_FILES = ("requirements.txt", "pyproject.toml", "Pipfile", "setup.py", "Procfile", "Dockerfile",
                        "Containerfile")
FINAL_DEPLOY_STATUSES = ("ready", "failed", "exported", "deleted")
# `Prefer: wait=N` (RFC 7240) on a deploy creation: the API runs the steps inside the request, up to N seconds
# (the API caps it at 20, 10 s under the gateway's 30 s timeout), and returns the preview access token in the same
# response; a static site is usually ready in one call. What is left is followed step by step as before.
PREFER_WAIT_S = 20

#: Stable exit codes. Scripts may rely on them; new failures get NEW numbers, never a reused one.
EXIT = {
    "ok": 0,
    "api_error": 1,         # any other 4xx answer of the API
    "usage": 2,             # bad arguments, unreadable local file, key on the command line
    "not_logged_in": 3,     # no key, malformed key, or a credentials file readable by others
    "auth": 4,              # 401 or 403: key invalid, revoked, or missing the scope
    "not_found": 5,         # 404
    "conflict": 6,          # 409 (idempotency key reused for another request, deploy busy)
    "rate_limited": 7,      # 429
    "unavailable": 8,       # 5xx
    "network": 9,           # the API could not be reached
    "deploy_failed": 10,    # `deploy start --follow` ended with a failed deploy
}
EXIT_HELP = "exit codes: " + ", ".join("%d %s" % (v, k) for k, v in EXIT.items())


class CliError(Exception):
    """A failure with its stable exit code; `message` never carries the API key."""

    def __init__(self, exit_name, message, *, status=None, code=None, body=None):
        super().__init__(message)
        self.exit_name, self.message, self.status, self.code, self.body = exit_name, message, status, code, body
        self.next_action = next_action_of(body)


def next_action_of(body):
    """The API's `next_action` (`detail.next_action`, else top level): {code, hint, docs_url, console_url?} or None.
    Only its known string fields are kept, the hint without anything that looks like a key."""
    if not isinstance(body, dict):
        return None
    detail = body.get("detail")
    for candidate in ((detail.get("next_action") if isinstance(detail, dict) else None), body.get("next_action")):
        if isinstance(candidate, dict) and isinstance(candidate.get("code"), str) \
                and isinstance(candidate.get("hint"), str):
            return {k: KEY_LIKE.sub("gln_***_", candidate[k]) for k in ("code", "hint", "docs_url", "console_url")
                    if isinstance(candidate.get(k), str)}
    return None


# ----------------------------------------------------------------------------------------------- configuration
def config_dir(env):
    if env.get(CONFIG_ENV):
        return env[CONFIG_ENV]
    if os.name == "nt" and env.get("APPDATA"):
        return os.path.join(env["APPDATA"], "galon")
    base = env.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "galon")


def credentials_path(env):
    return os.path.join(config_dir(env), CREDENTIALS)


def save_credentials(env, key, base):
    """Write the key with mode 0600 in a 0700 folder, atomically: the file never exists with wider rights."""
    folder = config_dir(env)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(folder, 0o700)
    final = os.path.join(folder, CREDENTIALS)
    temp = "%s.%s.tmp" % (final, uuid.uuid4().hex)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"api_key": key, "api_base": base}, f)
            f.flush()
            os.fsync(f.fileno())
        if os.name != "nt":
            os.chmod(temp, 0o600)
        os.replace(temp, final)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise
    return final


def load_credentials(env):
    path = credentials_path(env)
    try:
        info = os.stat(path)
    except FileNotFoundError:
        return {}
    if os.name != "nt" and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise CliError("not_logged_in", "%s is readable by other users: run chmod 600 on it, or galon login again."
                       % path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
    except (OSError, ValueError):
        raise CliError("not_logged_in", "%s is unreadable: run galon login again." % path) from None
    return value if isinstance(value, dict) else {}


def _connexion():
    """`galon_connexion` (connexion sans clé, lot ia-mcp-oauth), à côté de ce fichier : chargé à la demande, pour qu'un
    import de galon.py par chemin (bancs) n'exige pas que son dossier soit sur sys.path."""
    import importlib.util
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "galon_connexion.py")
    spec = importlib.util.spec_from_file_location("galon_connexion", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Espace:
    """This module's namespace, live, for galon_commandes.py (nothing copied: a test that replaces a name here is seen)."""

    def __getattr__(self, nom):
        try:
            return globals()[nom]
        except KeyError:
            raise AttributeError(nom) from None


_EXTENSION = {}


def _extension():
    """`galon_commandes` (every action of the API, doctor, whoami, init, open, link, upgrade, completion, mcp...),
    next to this file, loaded once, by path like `galon_connexion`."""
    if "module" not in _EXTENSION:
        import importlib.util
        chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "galon_commandes.py")
        spec = importlib.util.spec_from_file_location("galon_commandes", chemin)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _EXTENSION["module"] = module
    return _EXTENSION["module"]


def resolve_key(env):
    jeton = (env.get(TOKEN_ENV) or "").strip()
    if jeton:
        if not _TOKEN_FORM.fullmatch(jeton) or KEY_LIKE.match(jeton):
            raise CliError("not_logged_in", "%s is not a sign-in token (use %s for an API key)." % (TOKEN_ENV, KEY_ENV))
        return jeton
    key = (env.get(KEY_ENV) or "").strip()
    creds = {} if key else load_credentials(env)
    if not key and creds.get("format") == "galon.cli.oauth.v1":
        connexion = _connexion()
        try:
            jeton, neuf = connexion.jeton_courant(creds)
        except connexion.ConnexionRefusee as e:
            raise CliError("not_logged_in", str(e)) from None
        if neuf is not creds:
            connexion.ecrire_identifiants(credentials_path(env), neuf)
        return jeton
    key = key or str(creds.get("api_key") or "").strip()
    if not key:
        raise CliError("not_logged_in", "Not logged in: run galon login (or set %s)." % KEY_ENV)
    if not KEY_FORM.fullmatch(key):
        raise CliError("not_logged_in", "The stored Galon API key is malformed: run galon login again.")
    return key


def resolve_base(args, env):
    base = args.api or env.get(BASE_ENV) or str(load_credentials(env).get("api_base") or "") or DEFAULT_BASE
    return check_base(base)


def _loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_base(base):
    """HTTPS only — plain HTTP is accepted for a loopback address (a local server), never elsewhere: the key would
    travel in clear."""
    parts = urlparse.urlsplit(str(base).strip())
    if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password \
            or parts.query or parts.fragment:
        raise CliError("usage", "Invalid API address: %s" % parts.geturl()[:200])
    if parts.scheme == "http" and not _loopback(parts.hostname):
        raise CliError("usage", "Refused: plain http would send your key in clear. Use https.")
    return parts.geturl().rstrip("/")


# ----------------------------------------------------------------------------------------------- HTTP
class Api:
    """The REST calls of the CLI. `opener(request, timeout)` is urllib's, injectable for a test server."""

    def __init__(self, base, key, *, opener=None):
        self.base, self._key = base, key
        self._open = opener or urlrequest.urlopen

    def call(self, method, path, *, query=None, body=None, idempotency_key=None, allow_202=False, raw=None,
             content_type=None, extra_headers=None, prefix="/v1"):
        url = self.base + prefix + path
        if query:
            url += "?" + urlparse.urlencode({k: v for k, v in query.items() if v is not None})
        headers = {"Authorization": "Bearer " + self._key, "Accept": "application/json",
                   "User-Agent": "galon-cli/" + VERSION}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif raw is not None:
            data = raw
            headers["Content-Type"] = content_type or "application/octet-stream"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        if extra_headers:
            headers.update({str(k): str(v) for k, v in extra_headers.items()})
        req = urlrequest.Request(url, data=data, method=method, headers=headers)
        delay = TIMEOUT_S if raw is None else max(TIMEOUT_S, len(raw) // (256 * 1024))
        try:
            with self._open(req, timeout=delay) as resp:
                status, raw, retry = resp.status, resp.read(), resp.headers.get("Retry-After")
        except urlerror.HTTPError as exc:
            raw = exc.read() if hasattr(exc, "read") else b""
            raise api_failure(exc.code, raw) from None
        except (urlerror.URLError, OSError, ValueError) as exc:
            raise CliError("network", "Cannot reach %s (%s)." % (self.base, type(exc).__name__)) from None
        value = _json(raw)
        if status >= 400:
            raise api_failure(status, raw)
        if allow_202:
            return status, value, retry
        return value


def _json(raw):
    try:
        return json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, ValueError):
        return {}


def api_failure(status, raw):
    value = _json(raw)
    detail = value.get("detail") if isinstance(value, dict) else None
    code = message = None
    if isinstance(detail, dict):
        code, message = detail.get("code"), detail.get("message")
    elif isinstance(detail, str):
        message = detail
    code = code if isinstance(code, str) and code else "http_%d" % status
    message = message if isinstance(message, str) and message else code
    message = KEY_LIKE.sub("gln_***_", message)
    if status in (401, 403):
        name = "auth"
    elif status == 404:
        name = "not_found"
    elif status == 409:
        name = "conflict"
    elif status == 429:
        name = "rate_limited"
    elif status >= 500:
        name = "unavailable"
    else:
        name = "api_error"
    return CliError(name, message, status=status, code=code, body=value)


def upload_bytes(capability, data, *, opener=None):
    """PUT the bytes to the one-time upload address returned by the API, with ITS headers only: the API key is
    never sent there."""
    url = str(capability.get("url") or "")
    parts = urlparse.urlsplit(url)
    if capability.get("method") != "PUT" or not parts.hostname \
            or not (parts.scheme == "https" or (parts.scheme == "http" and _loopback(parts.hostname))):
        raise CliError("api_error", "The upload address returned by the API is not usable.")
    headers = {str(k): str(v) for k, v in (capability.get("headers") or {}).items()
               if str(k).lower() != "authorization"}
    req = urlrequest.Request(url, data=data, method="PUT", headers=headers)
    try:
        with (opener or urlrequest.urlopen)(req, timeout=max(TIMEOUT_S, len(data) // (256 * 1024))) as resp:
            if resp.status >= 300:
                raise CliError("unavailable", "The upload was refused (%d)." % resp.status)
    except urlerror.HTTPError as exc:
        raise CliError("unavailable" if exc.code >= 500 else "api_error",
                       "The upload was refused (%d)." % exc.code, status=exc.code) from None
    except (urlerror.URLError, OSError) as exc:
        raise CliError("network", "Cannot reach the upload address (%s)." % type(exc).__name__) from None


# ----------------------------------------------------------------------------------------------- output
def table(rows, columns, out):
    if not rows:
        print("(none)", file=out)
        return
    cells = [[str(r.get(c) if r.get(c) is not None else "-") for c in columns] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
    print("  ".join(c.upper().ljust(w) for c, w in zip(columns, widths)).rstrip(), file=out)
    for row in cells:
        print("  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip(), file=out)


def pairs(items, out):
    width = max(len(k) for k, _ in items)
    for k, v in items:
        print("%s  %s" % (k.ljust(width), "-" if v is None else v), file=out)


def show_deploy(journey, out, token=None):
    pairs([("Deploy", journey.get("id")), ("Status", journey.get("status")),
           ("Stage", journey.get("current_stage")),
           ("Preview", (journey.get("preview") or {}).get("url"))], out)
    for step in journey.get("steps") or ():
        print("  %-10s %s (%s attempt%s)" % (step.get("id"), step.get("status"), step.get("attempts"),
                                            "" if step.get("attempts") == 1 else "s"), file=out)
    error = journey.get("error")
    if isinstance(error, dict):
        print("Error  %s" % (error.get("code") or error), file=out)
    if token:
        print("Preview access token (shown once): %s" % token, file=out)


def show_job(job, out):
    pairs([("Job", job.get("id")), ("Type", job.get("type")), ("Status", job.get("status"))], out)
    result = job.get("result")
    if result:
        print(json.dumps(result, indent=2, ensure_ascii=False), file=out)


# ----------------------------------------------------------------------------------------------- commands
def _idem(given, prefix="cli"):
    return given or "%s-%s" % (prefix, uuid.uuid4().hex)


def _expires(seconds, now):
    if not 60 <= seconds <= MAX_PREVIEW_S:
        raise CliError("usage", "--expires-in must be between 60 and %d seconds." % MAX_PREVIEW_S)
    return (now() + timedelta(seconds=seconds)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def cmd_login(ctx):
    env = ctx["env"]
    args = ctx["args"]
    key = (env.get(KEY_ENV) or "").strip()
    stdin = ctx["stdin"]
    interactif = hasattr(stdin, "isatty") and stdin.isatty()
    # Sans clé fournie, un terminal se connecte par le navigateur (Roland 11/11 : « pour ne pas voir des clés
    # partout ») ; une clé passée par l'environnement, par --with-key ou par l'entrée standard (CI) reste acceptée.
    if not key and not getattr(args, "with_key", False) and interactif:
        connexion = _connexion()
        try:
            sans_navigateur = getattr(args, "no_browser", False)
            creds = connexion.connecter(resolve_base(args, env), navigateur=not sans_navigateur,
                                        afficher=lambda texte: print(texte, file=sys.stderr),
                                        coller=stdin.readline if sans_navigateur else None)
        except connexion.ConnexionRefusee as e:
            raise CliError("not_logged_in", str(e)) from None
        path = connexion.ecrire_identifiants(credentials_path(env), creds)
        view = {"logged_in": True, "method": "browser", "credentials": path}
        return view, lambda out: pairs([("Logged in", "yes (browser, no key)"), ("Stored in", path)], out)
    if not key:
        if hasattr(stdin, "isatty") and stdin.isatty():
            key = ctx["getpass"]("Galon API key (input hidden): ").strip()
        else:
            key = (stdin.readline() or "").strip()
    if not KEY_FORM.fullmatch(key):
        raise CliError("not_logged_in", "This is not a Galon API key (gln_test_... or gln_live_...).")
    base = resolve_base(ctx["args"], env)
    tools = Api(base, key, opener=ctx["opener"]).call("GET", "/tools")
    path = save_credentials(env, key, base)
    view = {"logged_in": True, "project_id": tools.get("project_id"), "environment": tools.get("environment"),
            "credentials": path}
    return view, lambda out: pairs([("Logged in", "yes"), ("Project", view["project_id"]),
                                    ("Environment", view["environment"]), ("Key stored in", path)], out)


def cmd_logout(ctx):
    path = credentials_path(ctx["env"])
    try:
        os.unlink(path)
        removed = True
    except FileNotFoundError:
        removed = False
    view = {"logged_out": True, "removed": removed}
    return view, lambda out: print("Logged out." if removed else "No stored key.", file=out)


def cmd_projects(ctx):
    tools = ctx["api"]().call("GET", "/tools")
    rows = [{"project": tools.get("project_id"), "environment": tools.get("environment"),
             "tools": len(tools.get("tools") or ())}]
    return tools, lambda out: (table(rows, ["project", "environment", "tools"], out),
                               print("A key belongs to one project; list all projects in the console.", file=out))


def cmd_status(ctx):
    a, api = ctx["args"], ctx["api"]()
    if not a.id:
        tools = api.call("GET", "/tools")
        return tools, lambda out: (pairs([("Project", tools.get("project_id")),
                                          ("Environment", tools.get("environment"))], out),
                                   table(tools.get("tools") or [], ["id", "scope"], out))
    if a.id.startswith("djy_"):
        value = api.call("GET", "/deploy/journeys/" + _segment(a.id))
        return value, lambda out: show_deploy(value.get("journey") or {}, out)
    value = api.call("GET", "/jobs/" + _segment(a.id))
    return value, lambda out: show_job(value.get("job") or {}, out)


def _segment(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value or ""):
        raise CliError("usage", "Invalid id: %s" % (value or "")[:80])
    return value


def _prefer_wait():
    """The `Prefer: wait=N` header of a deploy creation (see PREFER_WAIT_S); an older server simply ignores it."""
    return {"Prefer": "wait=%d" % PREFER_WAIT_S}


def _follow(ctx, api, journey, max_steps):
    """Run the steps of a deploy until it is ready or failed (or `max_steps`): (final journey, access token)."""
    token, final = None, journey
    for _ in range(max_steps):
        if final.get("status") in FINAL_DEPLOY_STATUSES or final.get("current_stage") == "complete":
            break
        status, value, retry = api.call("POST", "/deploy/journeys/%s/resume" % _segment(journey.get("id")),
                                        allow_202=True)
        final = value.get("journey") or final
        token = value.get("preview_access_token") or token
        if status == 202:
            ctx["sleep"](min(5, max(1, int(retry) if str(retry or "").isdigit() else 1)))
    return final, token


def cmd_deploy_start(ctx):
    a, api = ctx["args"], ctx["api"]()
    key = _idem(a.idempotency_key, "deploy-cli")
    body = {"intention": {"installation_ref": a.installation, "repository": a.repository,
                          "commit_sha": a.commit, "root_path": a.root or "", "domain": a.domain},
            "expires_at": _expires(a.expires_in, ctx["now"])}
    created = api.call("POST", "/deploy/journeys", body=body, idempotency_key=key,
                       extra_headers=_prefer_wait() if a.follow else None)
    journey = created.get("journey") or {}
    token, final = created.get("preview_access_token") or None, journey
    if a.follow:
        final, suivi = _follow(ctx, api, journey, a.max_steps)
        token = suivi or token
    view = {"idempotency_key": key, "journey": final}
    if token:
        view["preview_access_token"] = token
    if a.follow and final.get("status") == "failed":
        ctx["exit_override"] = "deploy_failed"

    def human(out):
        show_deploy(final, out, token)
        print("Idempotency key  %s  (reuse it to retry this exact deploy)" % key, file=out)
    return view, human


def zip_folder(root, left_out=None):
    """The ZIP of a site or app folder, in memory: (bytes, file count). index.html (or, for an app, one of
    SERVER_PROJECT_FILES) must be at its root; a link is
    refused (never followed); .git, .hg, .svn, .DS_Store and Thumbs.db are left out. Paths use "/"."""
    import io
    import zipfile
    if not os.path.isdir(root):
        raise CliError("usage", "%s is not a folder." % root)
    def regular(name):
        return os.path.isfile(os.path.join(root, name)) and not os.path.islink(os.path.join(root, name))
    # A static site (index.html) or a server app (Python: requirements.txt, pyproject.toml, Pipfile, setup.py, Procfile;
    # or its own Dockerfile). The API decides whether server apps are served for this account.
    if not regular("index.html") and not any(regular(name) for name in SERVER_PROJECT_FILES):
        raise CliError("usage", "No index.html (static site) nor %s (app) at the root of %s: deploy the folder that "
                                "contains it (often dist or build for a site)." % (", ".join(SERVER_PROJECT_FILES), root))
    found = []
    for here, dirs, files in os.walk(root, followlinks=False):
        for name in list(dirs):
            if os.path.islink(os.path.join(here, name)):
                raise CliError("usage", "%s is a link: links are not deployed." % os.path.join(here, name))
        dirs[:] = sorted(d for d in dirs if d not in SKIPPED_DIRS)
        for name in sorted(files):
            full = os.path.join(here, name)
            if name in SKIPPED_FILES:
                continue
            if os.path.islink(full) or not os.path.isfile(full):
                raise CliError("usage", "%s is not a regular file: links are not deployed." % full)
            found.append((os.path.relpath(full, root).replace(os.sep, "/"), full))
            if len(found) > MAX_SITE_FILES:
                raise CliError("usage", "More than %d files in %s." % (MAX_SITE_FILES, root))
    names = {rel for rel, _full in found}
    if left_out is not None and "index.html" in names and "package.json" not in names \
            and not any(n in names for n in SERVER_PROJECT_FILES):
        # A static site: the files the API would not publish (README, *.md, a deploy.mjs script...) are not sent, and
        # the caller says which (same lists as the server, galon_catalogue.STATIC_*).
        skipped = _extension().static_left_out(sorted(names))
        left_out.extend(skipped)
        drop = {name for name, _why in skipped}
        found = [(rel, full) for rel, full in found if rel not in drop]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel, full in found:
            info = zipfile.ZipInfo(rel, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            with open(full, "rb") as f:
                archive.writestr(info, f.read())
            if buffer.tell() > MAX_ARCHIVE_BYTES:
                raise CliError("usage", "The site is larger than %d MB once zipped." % (MAX_ARCHIVE_BYTES >> 20))
    data = buffer.getvalue()
    if len(data) > MAX_ARCHIVE_BYTES:
        raise CliError("usage", "The site is larger than %d MB once zipped." % (MAX_ARCHIVE_BYTES >> 20))
    return data, len(found)


def cmd_deploy_folder(ctx):
    """`galon deploy ./dist` : POST /v1/deploy/archives (the folder as a ZIP), then the steps until ready or failed."""
    a = ctx["args"]
    # Without --dry-run the sign-in is checked FIRST (exit 3 before any look at the folder); a dry run needs none.
    api = None if getattr(a, "dry_run", False) else ctx["api"]()
    left_out = []
    data, count = zip_folder(a.path, left_out=left_out)
    for name, why in left_out:
        print("warning: %s not sent (%s)" % (name, why), file=ctx.get("stderr") or sys.stderr)
    if getattr(a, "dry_run", False):
        # Nothing is sent and no sign-in is needed: what would be uploaded, and what is left out.
        view = {"dry_run": True, "folder": os.path.abspath(a.path), "files": count, "zip_bytes": len(data),
                "not_sent": [{"path": name, "reason": why} for name, why in left_out]}
        return view, lambda out: print("Would upload %d file%s (%d bytes zipped) from %s (dry run: nothing was sent)"
                                       % (count, "" if count == 1 else "s", len(data), view["folder"]), file=out)
    key = _idem(a.idempotency_key, "deploy-folder")
    query = {"expires_at": _expires(a.expires_in, ctx["now"])} if a.expires_in is not None else None
    created = api.call("POST", "/deploy/archives", query=query, raw=data, content_type="application/zip",
                       idempotency_key=key, extra_headers=None if a.no_follow else _prefer_wait())
    journey = created.get("journey") or {}
    token, final = created.get("preview_access_token") or None, journey
    if not a.no_follow:
        final, suivi = _follow(ctx, api, journey, a.max_steps)
        token = suivi or token
    view = {"idempotency_key": key, "archive": created.get("archive"), "journey": final}
    if left_out:
        view["not_sent"] = [{"path": name, "reason": why} for name, why in left_out]
    if token:
        view["preview_access_token"] = token
    if not a.no_follow and final.get("status") == "failed":
        ctx["exit_override"] = "deploy_failed"

    def human(out):
        print("Uploaded %d file%s (%d bytes zipped)" % (count, "" if count == 1 else "s", len(data)), file=out)
        show_deploy(final, out, token)
        print("Idempotency key  %s  (reuse it to retry this exact deploy)" % key, file=out)
    return view, human


def deploy_folder_alias(argv):
    """`galon deploy ./dist` is `galon deploy folder ./dist`: a deploy argument that is no action is a folder."""
    actions = {"start", "advance", "get", "list", "logs", "folder"} | _extension().deploy_actions()
    for i, arg in enumerate(argv):
        if arg == "deploy":
            nxt = argv[i + 1] if i + 1 < len(argv) else None
            if nxt is not None and not nxt.startswith("-") and nxt not in actions:
                return argv[:i + 1] + ["folder"] + argv[i + 1:]
            return argv
        if not arg.startswith("-") and argv[i - 1:i] != ["--api"]:
            return argv
    return argv


def cmd_deploy_advance(ctx):
    status, value, _retry = ctx["api"]().call("POST", "/deploy/journeys/%s/resume" % _segment(ctx["args"].id),
                                              allow_202=True)
    return value, lambda out: show_deploy(value.get("journey") or {}, out, value.get("preview_access_token"))


def cmd_deploy_get(ctx):
    value = ctx["api"]().call("GET", "/deploy/journeys/" + _segment(ctx["args"].id))
    return value, lambda out: show_deploy(value.get("journey") or {}, out)


def cmd_deploy_list(ctx):
    a = ctx["args"]
    if not 1 <= a.limit <= 100:
        raise CliError("usage", "--limit must be between 1 and 100.")
    value = ctx["api"]().call("GET", "/deploy/journeys", query={"limit": a.limit})
    rows = [{"id": x.get("id"), "status": x.get("status"), "stage": x.get("current_stage"),
             "commit": str((x.get("source") or {}).get("commit_sha") or "")[:12] or None,
             "created": x.get("created_at"), "preview": (x.get("preview") or {}).get("url")}
            for x in value.get("items") or ()]
    return value, lambda out: table(rows, ["id", "status", "stage", "commit", "created", "preview"], out)


def _print_build_lines(lines, out):
    for line in lines or ():
        print("%s  %s" % (line.get("stage") or "-", line.get("text") if line.get("text") is not None else ""),
              file=out)


def cmd_deploy_logs(ctx):
    """The build log of a deploy; with --follow, polls from the last line read until the build has ended."""
    a, api, out = ctx["args"], ctx["api"](), ctx["stdout"]
    path = "/deploy/journeys/%s/build-logs" % _segment(a.id)
    if a.after < 0:
        raise CliError("usage", "--after must be 0 or more.")
    value = api.call("GET", path, query={"after": a.after})
    lines = list(value.get("lines") or ())
    if a.follow and not ctx["args"].json:
        _print_build_lines(lines, out)
    polls = 0
    while a.follow and not value.get("complete") and value.get("status") == "running" and polls < a.max_polls:
        polls += 1
        ctx["sleep"](2)
        value = api.call("GET", path, query={"after": int(value.get("next") or 0)})
        batch = list(value.get("lines") or ())
        lines.extend(batch)
        if not ctx["args"].json:
            _print_build_lines(batch, out)
    final = dict(value, lines=lines)
    if a.follow and final.get("status") == "failed":
        ctx["exit_override"] = "deploy_failed"

    def human(out):
        if not a.follow:
            _print_build_lines(lines, out)
        pairs([("Build", final.get("status")), ("Code", final.get("code")),
               ("Failure line", final.get("failure_line")), ("Duration ms", final.get("duration_ms"))], out)
    return final, human


def cmd_logs(ctx):
    a = ctx["args"]
    if not 1 <= a.lines <= 1000:
        raise CliError("usage", "--lines must be between 1 and 1000.")
    value = ctx["api"]().call("GET", "/deploy/runtime/%s/logs" % _segment(a.instance), query={"lines": a.lines})

    def human(out):
        for line in value.get("lines") or ():
            print(line, file=out)
        if value.get("code"):
            print("Status  %s (%s)" % (value.get("status"), value.get("code")), file=out)
    return value, human


_ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]{0,127}$")


def env_file_text(variables):
    """PURE: the .env text of `galon env pull`. A public variable is NAME="value" (escaped); a secret is a comment
    with its name only: its value is never returned by the API, and never written."""
    lines = ["# Written by galon env pull. Secret values are never downloaded: set them locally."]
    for var in variables:
        name = var.get("name") if isinstance(var, dict) else None
        if not isinstance(name, str) or not _ENV_NAME.fullmatch(name):
            continue
        if var.get("secret") is not False or not isinstance(var.get("value"), str):
            lines.append("# %s=  (secret: value not downloaded)" % name)
            continue
        value = var["value"].replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
        lines.append('%s="%s"' % (name, value))
    return "\n".join(lines) + "\n"


def write_private(path, text):
    """Write `text` to `path` in mode 0600, atomically (never visible with wider rights)."""
    folder = os.path.dirname(os.path.abspath(path))
    temp = os.path.join(folder, ".%s.%s.tmp" % (os.path.basename(path), uuid.uuid4().hex))
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def cmd_env_pull(ctx):
    a = ctx["args"]
    if os.path.exists(a.file) and not a.yes:
        raise CliError("usage", "%s exists: add --yes to replace it." % a.file)
    value = ctx["api"]().call("GET", "/deploy/env")
    variables = [v for v in value.get("variables") or () if isinstance(v, dict)]
    try:
        write_private(a.file, env_file_text(variables))
    except OSError as exc:
        raise CliError("usage", "Cannot write %s (%s)." % (a.file, type(exc).__name__)) from None
    named = [v for v in variables if isinstance(v.get("name"), str) and _ENV_NAME.fullmatch(v["name"])]
    public = sum(1 for v in named if v.get("secret") is False and isinstance(v.get("value"), str))
    view = {"file": a.file, "environment": value.get("environment"), "revision": value.get("revision"),
            "public": public, "secret_names": len(named) - public}
    # The values stay in the file: neither the text nor the JSON output carries one.
    return view, lambda out: pairs([("Wrote", a.file), ("Environment", view["environment"]),
                                    ("Public variables", public),
                                    ("Secrets (names only)", view["secret_names"])], out)


def _show_production(value, out):
    pointer = (value.get("production") or {}).get("production") or {}
    current = pointer.get("current") if isinstance(pointer.get("current"), dict) else {}
    previous = pointer.get("previous") if isinstance(pointer.get("previous"), dict) else {}
    pairs([("Release", value.get("release_id")),
           ("Promoted", value.get("promoted") if "promoted" in value else None),
           ("Serving", current.get("release_id")), ("Previous", previous.get("release_id"))], out)


def cmd_promote(ctx):
    a = ctx["args"]
    if not a.yes:
        raise CliError("usage", "Promoting changes what your production domains serve: add --yes.")
    value = ctx["api"]().call("POST", "/deploy/production/promote", body={"journey_id": _segment(a.id)})
    return value, lambda out: _show_production(value, out)


def cmd_rollback(ctx):
    if not ctx["args"].yes:
        raise CliError("usage", "Rolling back changes what your production domains serve: add --yes.")
    value = ctx["api"]().call("POST", "/deploy/production/rollback")
    return value, lambda out: _show_production(value, out)


def cmd_domains(ctx):
    a, api = ctx["args"], ctx["api"]()
    if a.action == "list":
        value = api.call("GET", "/domain-portfolio")
        return value, lambda out: table(value.get("domains") or [], ["domain", "status", "renewal_at", "auto_renew"],
                                        out)
    if a.action == "orders":
        value = api.call("GET", "/domain-orders")
        return value, lambda out: table(value.get("orders") or [], ["id", "domain", "operation", "status"], out)
    if a.action == "notices":
        value = api.call("GET", "/domain-notices")
        return value, lambda out: table(value.get("notices") or [], ["domain_id", "type", "expiration_at"], out)
    if a.action == "quote-get":
        value = api.call("GET", "/domain-quotes/" + _segment(a.id))
        quote = value.get("quote") or {}
        price = quote.get("sale_price") or {}
        return value, lambda out: pairs([("Quote", quote.get("id")), ("Domain", quote.get("domain")),
                                         ("Operation", quote.get("operation")), ("Status", quote.get("status")),
                                         ("Price", "%s %s" % (price.get("amount_minor"), price.get("currency")))],
                                        out)
    if a.action == "check":
        body = {"type": "domain.lookup", "input": {"domain": a.name}}
    else:
        body = {"type": "domain.quote", "input": {"domain": a.name, "operation": a.operation, "period": a.period}}
    value = api.call("POST", "/jobs", body=body, idempotency_key=_idem(a.idempotency_key))
    job = value.get("job") or {}
    return value, lambda out: (show_job(job, out), print("Follow it with: galon status %s" % job.get("id"), file=out))


def _sha256_file(path, progress=None):
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                raise CliError("usage", "File too large: %s at most (multipart upload)." % human_bytes(MAX_UPLOAD_BYTES))
            if progress is not None:
                progress.update(size)
    if progress is not None:
        progress.finish()
    return "sha256:" + digest.hexdigest(), size


# ----------------------------------------------------------------------------------------------- large uploads
def human_bytes(n):
    n = float(max(0, n or 0))
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024
    return "%.1f GiB" % n


def _duration(seconds):
    if seconds is None:
        return "--:--"
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def progress_line(label, done, total, base, elapsed, width=24):
    """PURE: `label  42% [##########--------------] 1.2 GiB / 2.9 GiB  35.1 MiB/s  0:48 left`. The speed counts only
    the bytes sent by THIS run (`done - base`: a resumed upload does not look faster than it is)."""
    total = max(0, total)
    done = min(max(0, done), total) if total else 0
    ratio = done / total if total else 1.0
    filled = int(width * ratio)
    rate = (done - base) / elapsed if elapsed > 0 and done > base else 0.0
    left = (total - done) / rate if rate > 0 else (0 if done >= total else None)
    return "%s %3d%% [%s%s] %s / %s  %s/s  %s left" % (
        label, int(ratio * 100), "#" * filled, "-" * (width - filled), human_bytes(done), human_bytes(total),
        human_bytes(rate), _duration(left))


class Progress:
    """One line rewritten in place on `out` (stderr of a terminal); silent when `out` is None."""

    def __init__(self, out, total, label, *, clock=time.monotonic, every_s=0.2):
        self.out, self.total, self.label, self.clock, self.every_s = out, total, label, clock, every_s
        self.base = self.done = 0
        self.start = clock()
        self.last = None

    def resume_from(self, done):
        self.base = self.done = done
        self.start = self.clock()
        self.update(done, force=True)

    def update(self, done, force=False):
        self.done = done
        if self.out is None:
            return
        now = self.clock()
        if not force and self.last is not None and now - self.last < self.every_s and done < self.total:
            return
        self.last = now
        self.out.write("\r" + progress_line(self.label, done, self.total, self.base, now - self.start))
        self.out.flush()

    def finish(self):
        if self.out is not None and self.last is not None:
            self.update(self.done, force=True)
            self.out.write("\n")
            self.out.flush()


class _Chunks:
    """The bytes `[offset, offset + length)` of a file (or of `data`), as an iterable urllib body sent in 1 MiB
    blocks, each one reported to `on_bytes(sent so far)`. Iterated again on a retry: it reads the file again."""

    BLOCK = 1024 * 1024

    def __init__(self, length, on_bytes=None, *, path=None, offset=0, data=None):
        self.length, self.on_bytes, self.path, self.offset, self.data = length, on_bytes, path, offset, data

    def __len__(self):
        return self.length

    def __iter__(self):
        sent = 0
        if self.data is not None:
            view = memoryview(self.data)
            while sent < self.length:
                block = bytes(view[sent:sent + self.BLOCK])
                sent += len(block)
                yield block
                if self.on_bytes:
                    self.on_bytes(sent)
            return
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            while sent < self.length:
                block = f.read(min(self.BLOCK, self.length - sent))
                if not block:
                    raise OSError("the file is shorter than announced")
                sent += len(block)
                yield block
                if self.on_bytes:
                    self.on_bytes(sent)


def _upload_url(url):
    parts = urlparse.urlsplit(str(url or ""))
    if not parts.hostname or not (parts.scheme == "https" or (parts.scheme == "http" and _loopback(parts.hostname))):
        raise CliError("api_error", "The upload address returned by the API is not usable.")
    return str(url)


def transfer(method, url, headers=None, body=None, *, opener=None, timeout=None):
    """One request to the upload address (the capability URL, or URL + /multipart, /parts, /parts/{n}, /complete),
    WITHOUT the API key: the capability token is the only authority. Returns `(status, JSON)`; an HTTP error is an
    answer (the caller decides); an unreachable address raises `network`."""
    headers = {str(k): str(v) for k, v in (headers or {}).items() if str(k).lower() != "authorization"}
    if body is None and method in ("POST", "PUT", "DELETE"):
        body = b""
    if body is not None and not any(k.lower() == "content-length" for k in headers):
        headers["Content-Length"] = str(len(body))
    headers.setdefault("User-Agent", "galon-cli/" + VERSION)
    req = urlrequest.Request(_upload_url(url), data=body, method=method, headers=headers)
    try:
        with (opener or urlrequest.urlopen)(req, timeout=timeout or TIMEOUT_S) as resp:
            return resp.status, _json(resp.read())
    except urlerror.HTTPError as exc:
        raw = exc.read() if hasattr(exc, "read") else b""
        return exc.code, _json(raw)
    except (urlerror.URLError, OSError, ValueError) as exc:
        raise CliError("network", "Cannot reach the upload address (%s)." % type(exc).__name__) from None


def _code_of(value):
    detail = value.get("detail") if isinstance(value, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    return code if isinstance(code, str) else ""


def _instant(text):
    try:
        # Python 3.9 reads only 0 or 6 digits of fractions: they are dropped (a second does not matter here).
        moment = datetime.fromisoformat(re.sub(r"\.\d+", "", str(text)).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


class LargeUpload:
    """`galon storage put` of one file up to 5 GiB: begin (SHA-256 of the whole file announced), the bytes to the
    capability (one PUT up to the single-upload limit, parts above it), complete, commit.

    Resumable: the Idempotency-Key is derived from (bucket, key, SHA-256), so the same command run again replays the
    same upload; the platform answers which parts it already has, and only the missing ones are sent. The capability
    lasts 5 minutes at most: it is renewed by replaying begin with the same key."""

    def __init__(self, ctx, api, bucket, path, key, size, checksum, idem, progress):
        self.ctx, self.api, self.bucket, self.path, self.key = ctx, api, bucket, path, key
        self.size, self.checksum, self.idem, self.progress = size, checksum, idem, progress
        self.now, self.sleep, self.opener = ctx["now"], ctx["sleep"], ctx["upload_opener"]
        self.receipt, self.cap = {}, None
        self.single_limit = SINGLE_PUT_BYTES

    # -- the API side ---------------------------------------------------------------------------------------
    def begin(self):
        self.receipt = self.api.call("POST", "/storage/buckets/%s/uploads" % _segment(self.bucket),
                                     body={"key": self.key, "size_bytes": self.size, "checksum": self.checksum},
                                     idempotency_key=self.idem)
        self.cap = self.receipt.get("capability") or None
        return self.receipt

    def committed(self):
        return self.receipt.get("commit") if isinstance(self.receipt.get("commit"), dict) else None

    def commit(self):
        upload_id = _segment((self.receipt.get("upload") or {}).get("id"))
        for attempt in range(PART_ATTEMPTS):
            try:
                return self.api.call("POST", "/storage/uploads/%s/commit" % upload_id)
            except CliError as exc:
                if exc.exit_name not in ("unavailable", "network") or attempt == PART_ATTEMPTS - 1:
                    raise
                self.sleep(2 ** attempt)
        raise CliError("unavailable", "The commit kept failing.")

    def fresh(self):
        """Renews the capability when less than CAPABILITY_MARGIN_S is left, or when there is none (refused). A
        capability without `expires_at` is renewed only when the upload address refuses it."""
        expires = _instant((self.cap or {}).get("expires_at"))
        if self.cap is None or (expires is not None
                                and (expires - self.now()).total_seconds() < CAPABILITY_MARGIN_S):
            self.begin()
        if self.cap is None and self.committed() is None:
            raise CliError("api_error", "The API returned no upload address.")

    # -- the upload address ---------------------------------------------------------------------------------
    def send(self, method, suffix, headers=None, body=None, ok=(200, 201), timeout=None):
        """A request to the capability, with renewal and retries; returns `(status, JSON)` (ok or a final refusal)."""
        for attempt in range(PART_ATTEMPTS):
            self.fresh()
            if self.committed() is not None:
                return 0, {}
            try:
                status, value = transfer(method, self.cap["url"] + suffix, headers, body, opener=self.opener,
                                         timeout=timeout)
            except CliError:
                if attempt == PART_ATTEMPTS - 1:
                    raise
                self.sleep(min(30, 2 ** attempt))
                continue
            if status in ok:
                return status, value
            if status in _RENEW_STATUSES or (status == 412 and _code_of(value) == "storage_precondition_failed"):
                self.cap = None                             # expired or refused capability: a new one, same upload
                continue
            if status == 429 or status >= 500:
                self.sleep(min(30, 2 ** attempt))
                continue
            return status, value
        raise CliError("unavailable", "The upload address kept failing; run the same command again to resume.")

    def single(self):
        timeout = max(TIMEOUT_S, 120)
        for attempt in range(PART_ATTEMPTS):
            self.fresh()
            if self.committed() is not None:
                return self.committed()
            headers = dict(self.cap.get("headers") or {})
            if not any(k.lower() == "content-length" for k in headers):
                headers["Content-Length"] = str(self.size)
            body = _Chunks(self.size, self.progress.update, path=self.path)
            try:
                status, value = transfer("PUT", self.cap["url"], headers, body, opener=self.opener, timeout=timeout)
            except CliError:
                if attempt == PART_ATTEMPTS - 1:
                    raise
                self.sleep(min(30, 2 ** attempt))
                continue
            if status in (200, 201, 204):
                return self.commit()
            if status == 422:
                raise CliError("api_error", "The bytes received do not match the SHA-256 announced: was the file "
                                            "changed while it was sent?", status=status, code=_code_of(value))
            if status in _RENEW_STATUSES or status == 412:
                # Expired capability, or the bytes are already there (an earlier answer was lost): try the commit.
                try:
                    return self.commit()
                except CliError as exc:
                    if exc.status not in (409, 412):
                        raise
                self.cap = None
                continue
            if status == 429 or status >= 500:
                self.sleep(min(30, 2 ** attempt))
                continue
            raise CliError("api_error", "The upload was refused (%d%s)." % (
                status, ", " + _code_of(value) if _code_of(value) else ""), status=status, code=_code_of(value))
        raise CliError("unavailable", "The upload kept failing; run the same command again.")

    def _part_size(self, n, part_size, count):
        return part_size if n < count else self.size - part_size * (count - 1)

    def multipart(self):
        status, view = self.send("POST", "/multipart")
        if self.committed() is not None:
            return self.committed()
        if status == 409 and _code_of(view) == "storage_multipart_already_completed":
            return self.commit()
        if status == 404:
            raise CliError("api_error", "Files over %s need a multipart upload, which this account cannot use yet."
                           % human_bytes(self.single_limit), status=404, code=_code_of(view) or "not_found")
        if status not in (200, 201):
            raise CliError("api_error", "The multipart upload could not be opened (%d%s)." % (
                status, ", " + _code_of(view) if _code_of(view) else ""), status=status, code=_code_of(view))
        part_size = view.get("part_size_bytes")
        count = view.get("parts_count")
        if not isinstance(part_size, int) or part_size < 1 or not isinstance(count, int) \
                or count != -(-self.size // part_size) or count > PARTS_MAX:
            raise CliError("api_error", "The multipart upload answer is not usable.")
        have = {n for n in view.get("uploaded_parts") or [] if isinstance(n, int) and 1 <= n <= count}
        for _ in range(3):
            self.progress.resume_from(sum(self._part_size(n, part_size, count) for n in have))
            for n in range(1, count + 1):
                if n not in have:
                    self._send_part(n, part_size, count, have)
                    have.add(n)
            status, value = self.send("POST", "/complete", timeout=max(TIMEOUT_S, 300))
            if self.committed() is not None:
                return self.committed()
            if status in (200, 201):
                self.progress.finish()
                return self.commit()
            if status == 409 and _code_of(value) == "storage_multipart_incomplete":
                status, view = self.send("GET", "/parts")
                have = {n for n in (view.get("uploaded_parts") or []) if isinstance(n, int)} if status == 200 else set()
                continue
            if status == 422:
                raise CliError("api_error", "The assembled file does not match the SHA-256 announced: was the file "
                                            "changed while it was sent?", status=status, code=_code_of(value))
            raise CliError("api_error", "The parts could not be assembled (%d%s)." % (
                status, ", " + _code_of(value) if _code_of(value) else ""), status=status, code=_code_of(value))
        raise CliError("unavailable", "The parts could not be assembled; run the same command again to resume.")

    def _send_part(self, n, part_size, count, have):
        length = self._part_size(n, part_size, count)
        with open(self.path, "rb") as f:
            f.seek((n - 1) * part_size)
            data = f.read(length)
        if len(data) != length:
            raise CliError("usage", "%s is shorter than when the upload started." % self.path)
        base = sum(self._part_size(k, part_size, count) for k in have)
        headers = {"Content-Length": str(length), "X-Galon-Checksum-Sha256": hashlib.sha256(data).hexdigest()}
        body = _Chunks(length, lambda sent: self.progress.update(base + sent), data=data)
        status, value = self.send("PUT", "/parts/%d" % n, headers, body, timeout=max(TIMEOUT_S, 120))
        if self.committed() is not None or status in (200, 201):
            return
        if status == 422:
            raise CliError("api_error", "Part %d does not match its SHA-256: was the file changed while it was sent?"
                           % n, status=status, code=_code_of(value))
        raise CliError("api_error", "Part %d was refused (%d%s)." % (
            n, status, ", " + _code_of(value) if _code_of(value) else ""), status=status, code=_code_of(value))

    def run(self, single_limit):
        self.single_limit = single_limit
        self.begin()
        if self.committed() is not None:
            return self.committed()
        if self.size <= single_limit:
            done = self.single()
        else:
            done = self.multipart()
        self.progress.finish()
        return done


def _single_limit(api, size):
    """The project's single-upload limit (GET /storage/limits), read only when it matters; the default otherwise."""
    if size <= PART_BYTES:
        return SINGLE_PUT_BYTES
    try:
        value = api.call("GET", "/storage/limits")
    except CliError:
        return SINGLE_PUT_BYTES
    limit = value.get("single_upload_bytes") if isinstance(value, dict) else None
    return limit if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 else SINGLE_PUT_BYTES


def cmd_storage(ctx):
    a, api = ctx["args"], ctx["api"]()
    if a.action == "buckets":
        value = api.call("GET", "/storage/buckets", query={"limit": a.limit, "cursor": a.cursor})
        return value, lambda out: table(value.get("items") or value.get("buckets") or [],
                                        ["id", "name", "placement", "state"], out)
    if a.action == "create-bucket":
        value = api.call("POST", "/storage/buckets", body={"name": a.name, "placement": a.placement},
                         idempotency_key=_idem(a.idempotency_key))
        bucket = value.get("bucket") or {}
        return value, lambda out: pairs([("Bucket", bucket.get("id")), ("Name", bucket.get("name")),
                                         ("Placement", bucket.get("placement"))], out)
    if a.action == "objects":
        value = api.call("GET", "/storage/buckets/%s/objects" % _segment(a.bucket),
                         query={"limit": a.limit, "cursor": a.cursor})
        return value, lambda out: table(value.get("items") or [], ["id", "key", "size_bytes", "state"], out)
    if a.action == "info":
        value = api.call("GET", "/storage/objects/" + _segment(a.object))
        return value, lambda out: pairs(sorted((k, v) for k, v in value.items() if not isinstance(v, (dict, list))),
                                        out)
    if a.action == "usage":
        value = api.call("GET", "/storage/usage")
        return value, lambda out: pairs(sorted((k, v) for k, v in value.items() if not isinstance(v, (dict, list))),
                                        out)
    if a.action == "rm":
        if not a.yes:
            raise CliError("usage", "Deleting a file cannot be undone: add --yes.")
        value = api.call("DELETE", "/storage/objects/" + _segment(a.object))
        return value, lambda out: print("Deleted %s." % a.object, file=out)
    # put: reserve (SHA-256 announced), send the bytes to the capability (one PUT, or parts), confirm
    stderr = ctx["stderr"]
    show = not a.json and not a.no_progress and hasattr(stderr, "isatty") and stderr.isatty()
    try:
        size_now = os.path.getsize(a.file)
        checksum, size = _sha256_file(a.file, Progress(stderr if show and size_now > PART_BYTES else None,
                                                       size_now, "Hashing  "))
    except OSError as exc:
        raise CliError("usage", "Cannot read %s (%s)." % (a.file, type(exc).__name__)) from None
    key = a.key or os.path.basename(a.file)
    empreinte = hashlib.sha256(("%s\n%s\n%s" % (a.bucket, key, checksum)).encode("utf-8")).hexdigest()
    idem = a.idempotency_key or "put-" + empreinte[:40]          # the same file to the same place: the same key
    upload = LargeUpload(ctx, api, a.bucket, a.file, key, size, checksum, idem,
                         Progress(stderr if show else None, size, "Uploading"))
    try:
        committed = upload.run(_single_limit(api, size))
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command again to resume: the parts already received are kept.",
              file=stderr)
        raise
    except OSError as exc:
        raise CliError("usage", "Cannot read %s (%s)." % (a.file, type(exc).__name__)) from None
    obj = committed.get("object") or {}
    return committed, lambda out: pairs([("Uploaded", obj.get("id")), ("Key", obj.get("key") or key),
                                         ("Size", obj.get("size_bytes") or size), ("Checksum", checksum)], out)


# ----------------------------------------------------------------------------------------------- parser
def parser():
    p = argparse.ArgumentParser(prog="galon", description="Galon Cloud from the command line.", epilog=EXIT_HELP)
    p.add_argument("--api", help="API address (default: %s, or %s, or the one saved at login)"
                   % (DEFAULT_BASE, BASE_ENV))
    p.add_argument("--json", action="store_true", help="print the API JSON instead of text")
    p.add_argument("--version", action="version", version="galon " + VERSION)
    top = p.add_subparsers(dest="command", required=True)

    lg = top.add_parser("login", help="connect in the browser (no key); --with-key stores an API key instead (from %s, "
                                      "or typed: never echoed, never printed)" % KEY_ENV)
    lg.add_argument("--with-key", action="store_true", help="store an API key (servers and CI) instead of the browser")
    lg.add_argument("--no-browser", action="store_true",
                    help="print the login page address instead of opening it; on another device (ssh, a server), "
                         "sign in there, then paste here the address the browser ends on "
                         "(http://127.0.0.1:.../callback?...)")
    top.add_parser("logout", help="remove the stored key")
    top.add_parser("projects", help="the project and environment of the key")
    st = top.add_parser("status", help="key status, or a deploy (djy_...) or a job")
    st.add_argument("id", nargs="?")

    dp = top.add_parser("deploy", help="deploy a commit of a connected repository, or a static site folder "
                                       "(galon deploy ./dist)").add_subparsers(dest="action", required=True)
    fd = dp.add_parser("folder", help="deploy a static site folder (index.html at its root), or an app folder "
                                      "(requirements.txt, pyproject.toml, Procfile or Dockerfile at its root) where "
                                      "apps are served, to a preview, without a repository; galon deploy ./dist is "
                                      "the same")
    fd.add_argument("path", help="the folder that contains index.html (often dist or build), or the app's root")
    fd.add_argument("--expires-in", type=int, help="preview lifetime in seconds (max 7 days; default: 00:00 UTC "
                                                   "in 4 days)")
    fd.add_argument("--idempotency-key", help="reuse to retry the same deploy")
    fd.add_argument("--no-follow", action="store_true", help="upload and create the deploy, without running its steps")
    fd.add_argument("--max-steps", type=int, default=30)
    fd.add_argument("--dry-run", action="store_true", help="list what would be uploaded, send nothing (no sign-in "
                                                           "needed)")
    start = dp.add_parser("start", help="start a deploy")
    start.add_argument("--repository", required=True, help="owner/name")
    start.add_argument("--commit", required=True, help="full 40-character commit id")
    start.add_argument("--installation", required=True, help="repository connection id (ins_...)")
    start.add_argument("--domain", required=True)
    start.add_argument("--root", default="", help="folder of the site in the repository")
    start.add_argument("--expires-in", type=int, default=86400, help="preview lifetime in seconds (max 7 days)")
    start.add_argument("--idempotency-key", help="reuse to retry the same deploy")
    start.add_argument("--follow", action="store_true", help="run the steps until the deploy is ready or failed")
    start.add_argument("--max-steps", type=int, default=30)
    dp.add_parser("advance", help="run the next step").add_argument("id")
    dp.add_parser("get", help="read a deploy").add_argument("id")
    ls = dp.add_parser("list", help="recent preview deploys of the key's project")
    ls.add_argument("--limit", type=int, default=20)
    lg = dp.add_parser("logs", help="build log of a deploy")
    lg.add_argument("id")
    lg.add_argument("--after", type=int, default=0, help="first line number to read")
    lg.add_argument("--follow", action="store_true", help="keep reading until the build has ended")
    lg.add_argument("--max-polls", type=int, default=900)

    rl = top.add_parser("logs", help="runtime log of a server-rendered site instance (rti_...)")
    rl.add_argument("instance")
    rl.add_argument("--lines", type=int, default=200)
    ev = top.add_parser("env", help="environment variables").add_subparsers(dest="action", required=True)
    pl = ev.add_parser("pull", help="write variable names, and values of public variables, to a file (0600)")
    pl.add_argument("--file", default=".env.local")
    pl.add_argument("--yes", action="store_true", help="replace the file if it exists")
    pm = top.add_parser("promote", help="a verified preview deploy becomes production (live key)")
    pm.add_argument("id")
    pm.add_argument("--yes", action="store_true")
    top.add_parser("rollback", help="production goes back to the previous release (live key)").add_argument(
        "--yes", action="store_true")

    dm = top.add_parser("domains", help="domain names").add_subparsers(dest="action", required=True)
    dm.add_parser("list", help="domain names of the project")
    dm.add_parser("orders")
    dm.add_parser("notices")
    ck = dm.add_parser("check", help="availability and price")
    ck.add_argument("name")
    ck.add_argument("--idempotency-key")
    qt = dm.add_parser("quote", help="price an operation")
    qt.add_argument("name")
    qt.add_argument("--operation", choices=("create", "transfer", "renew", "restore"), default="create")
    qt.add_argument("--period", type=int, default=1)
    qt.add_argument("--idempotency-key")
    dm.add_parser("quote-get", help="read a quote").add_argument("id")

    sg = top.add_parser("storage", help="buckets and files").add_subparsers(dest="action", required=True)
    for name in ("buckets",):
        b = sg.add_parser(name)
        b.add_argument("--limit", type=int)
        b.add_argument("--cursor")
    cb = sg.add_parser("create-bucket")
    cb.add_argument("name")
    cb.add_argument("--placement", choices=("global", "eu", "africa-west"), default="global")
    cb.add_argument("--idempotency-key")
    ob = sg.add_parser("objects", help="files of a bucket")
    ob.add_argument("bucket")
    ob.add_argument("--limit", type=int)
    ob.add_argument("--cursor")
    sg.add_parser("info", help="a file's metadata").add_argument("object")
    sg.add_parser("usage")
    pt = sg.add_parser("put", help="upload a file (up to 5 GiB; large files go in parts, and the same command run "
                                   "again resumes an interrupted upload)")
    pt.add_argument("bucket")
    pt.add_argument("file")
    pt.add_argument("--key", help="path in the bucket (default: the file name)")
    pt.add_argument("--idempotency-key", help="default: derived from the bucket, the key and the file's SHA-256, so "
                                              "running the same command again resumes the same upload")
    pt.add_argument("--no-progress", action="store_true", help="no progress bar (it is shown only on a terminal)")
    rm = sg.add_parser("rm", help="delete a file")
    rm.add_argument("object")
    rm.add_argument("--yes", action="store_true")
    _extension().add_commands(p, top, _Espace())
    return p


COMMANDS = {("login", None): cmd_login, ("logout", None): cmd_logout, ("projects", None): cmd_projects,
            ("status", None): cmd_status, ("deploy", "start"): cmd_deploy_start,
            ("deploy", "advance"): cmd_deploy_advance, ("deploy", "get"): cmd_deploy_get,
            ("deploy", "list"): cmd_deploy_list, ("deploy", "logs"): cmd_deploy_logs, ("logs", None): cmd_logs,
            ("deploy", "folder"): cmd_deploy_folder,
            ("env", "pull"): cmd_env_pull, ("promote", None): cmd_promote, ("rollback", None): cmd_rollback}


def refuse_key_in_argv(argv):
    for arg in argv:
        low = arg.lower()
        if low.startswith("--api-key") or low.startswith("--key=gln") or KEY_LIKE.search(arg):
            return ("Refused: a key on the command line ends up in shell history and process lists. "
                    "Run galon login, or export %s." % KEY_ENV)
    return None


def main(argv=None, *, env=None, stdin=None, stdout=None, stderr=None, opener=None, upload_opener=None,
         now=None, sleep=None, getpass_=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    stdin, stdout, stderr = stdin or sys.stdin, stdout or sys.stdout, stderr or sys.stderr
    refusal = refuse_key_in_argv(argv)
    if refusal:
        print(refusal, file=stderr)
        return EXIT["usage"]
    argv = deploy_folder_alias(argv)
    try:
        args = parser().parse_args(argv)
    except SystemExit as exc:
        return EXIT["ok"] if not exc.code else EXIT["usage"]
    ctx = {"args": args, "env": env, "stdin": stdin, "opener": opener, "upload_opener": upload_opener or opener,
           "now": now or (lambda: datetime.now(timezone.utc)), "sleep": sleep or time.sleep,
           "getpass": getpass_ or getpass.getpass, "exit_override": None, "stdout": stdout, "stderr": stderr, "G": _Espace()}
    ctx["api"] = lambda: Api(resolve_base(args, env), resolve_key(env), opener=opener)
    # A catalogue action first: storage and domains also have hand-written sub-commands.
    command = (_extension().command_for(args) if getattr(args, "galon_action", None) else None) \
        or COMMANDS.get((args.command, getattr(args, "action", None))) or {
        "domains": cmd_domains, "storage": cmd_storage, "status": cmd_status}.get(args.command) \
        or _extension().command_for(args)
    try:
        value, human = command(ctx)
    except CliError as exc:
        suite = getattr(exc, "next_action", None)
        if args.json:
            erreur = {"code": exc.code or exc.exit_name, "status": exc.status, "message": exc.message}
            if suite:
                erreur["next_action"] = suite
            print(json.dumps({"error": erreur}, ensure_ascii=False), file=stderr)
        else:
            print("error: %s%s" % (exc.message, " (%s, %s)" % (exc.code, exc.status) if exc.status else ""),
                  file=stderr)
            champ = ((exc.body or {}).get("detail") or {}).get("field") if isinstance(exc.body, dict) \
                and isinstance((exc.body or {}).get("detail"), dict) else None
            if isinstance(champ, str) and champ and len(champ) <= 300:
                print("file: %s" % KEY_LIKE.sub("gln_***_", champ), file=stderr)
            if suite:
                print("next: %s%s" % (suite["hint"], " %s" % suite["console_url"] if suite.get("console_url")
                                      else ""), file=stderr)
        return EXIT[exc.exit_name]
    except KeyboardInterrupt:
        return 130
    if args.json:
        print(json.dumps(value, indent=2, ensure_ascii=False), file=stdout)
    else:
        human(stdout)
    return EXIT[ctx["exit_override"]] if ctx["exit_override"] else EXIT["ok"]


if __name__ == "__main__":
    sys.exit(main())
