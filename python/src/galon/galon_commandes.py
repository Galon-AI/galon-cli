"""The commands of `galon` beyond deploy, storage and domains (CLI exhaustive, 28/11/2026).

Loaded by galon.py from the same folder (like galon_connexion.py), standard library only:

* every action an AI assistant can run through the Galon MCP server (catalogue galon_catalogue.py, generated from the
  served catalogue) is a readable command, `galon <service> <action> [path values] [--query-option v] [--body JSON]`,
  and also `galon call <action> --param name=value`; `galon actions` lists them;
* doctor, whoami, init, open, link, unlink, upgrade, completion, mcp, secrets, team, ssh;
* a write that needs a person's approval (an app signed in by OAuth) prints the approval link; `--wait` asks for the
  approval and waits for the decision; `--dry-run` prints the exact request of a write without sending it;
* an example in the help of every command.

`G` is galon.py's own namespace (CliError, Api, EXIT, pairs, table, ...): nothing is copied from it.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import platform
import re
import stat
import sys
import tarfile
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

CONSOLE_DEFAULT = "https://cloud.galon.ai/cloud"
CONSOLE_ENV = "GALON_CONSOLE_URL"
TEMPLATES_OWNER = "Galon-AI"
TEMPLATES_REPOSITORY = "galon-templates"
#: The templates of the Galon-AI/galon-templates repository (`galon init <template>`).
TEMPLATES = {
    "static-site": "a static site (index.html, style.css) for a private preview",
    "function-hello": "a function that answers over HTTPS",
    "send-email": "send a transactional email",
    "search-index": "index documents and search them",
    "django-coming-soon": "a small Django app",
}
#: The public archive of the templates repository (an address in code, never a text shown to a person).
TEMPLATE_ARCHIVE = "https://codeload.github.com/%s/%s/tar.gz/%s"
MAX_TEMPLATE_BYTES = 25 * 1024 * 1024
MAX_TEMPLATE_FILES = 512
MAX_TEMPLATE_FILE_BYTES = 5 * 1024 * 1024
PYPI_JSON = "https://pypi.org/pypi/galon/json"
#: `galon upgrade` asks the registry of the channel that installed THIS galon, and only that one: a version is never
#: announced before it can be installed the way this copy was installed.
NPM_LATEST = "https://registry.npmjs.org/@galon-ai/cli/latest"
BREW_FORMULA = "https://raw.githubusercontent.com/Galon-AI/homebrew-tap/main/Formula/galon.rb"
GITHUB_LATEST = "https://api.github.com/repos/Galon-AI/galon-cli/releases/latest"
RELEASES_PAGE = "https://github.com/Galon-AI/galon-cli/releases/latest"
PIP_CHANNEL = "pip install --upgrade galon"
NPM_CHANNEL = "npm install -g @galon-ai/cli"
BREW_CHANNEL = "brew upgrade galon-ai/tap/galon"
BINARY_CHANNEL = "download it from " + RELEASES_PAGE
#: channel -> (where its latest version is read, the command that installs it)
CHANNELS = {
    "pip": ("PyPI", PIP_CHANNEL),
    "npm": ("npm", NPM_CHANNEL),
    "brew": ("Homebrew tap Galon-AI/tap", BREW_CHANNEL),
    "binary": ("the Galon CLI releases", BINARY_CHANNEL),
}
#: The install channels that are PUBLISHED. winget is added the day it is published, never before (a winget copy
#: is a standalone binary: it is told about the releases page).
PUBLISHED_CHANNELS = (PIP_CHANNEL, NPM_CHANNEL, BREW_CHANNEL)
LINK_DIR = ".galon"
LINK_FILE = "project.json"
SHELLS = ("bash", "zsh", "fish", "powershell")
MCP_CLIENTS = ("claude", "chatgpt", "cursor", "vscode")
_VALUE = re.compile(r"^[^\x00-\x1f\x7f]{0,2048}$")
_SEGMENT = re.compile(r"^(?!\.\.?$)[A-Za-z0-9@._:+~-]{1,253}$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CATALOGUE = _load("galon_catalogue")

#: An example for each command (shown at the end of its help). Generated actions get theirs from the catalogue.
EXAMPLES = {
    "login": "galon login            # or, on a server: GALON_API_KEY=... galon login --with-key",
    "logout": "galon logout",
    "projects": "galon projects",
    "status": "galon status djy_0123...  # a deploy; galon status alone shows the key's project",
    "deploy": "galon deploy ./dist",
    "deploy folder": "galon deploy ./dist --expires-in 86400",
    "deploy start": "galon deploy start --repository acme/site --commit <40 hex> --installation ins_... "
                    "--domain site.example --follow",
    "deploy advance": "galon deploy advance djy_0123...",
    "deploy get": "galon deploy get djy_0123...",
    "deploy list": "galon deploy list --limit 10",
    "deploy logs": "galon deploy logs djy_0123... --follow",
    "logs": "galon logs rti_0123... --lines 100",
    "env": "galon env pull --file .env.local",
    "env pull": "galon env pull --file .env.local",
    "promote": "galon promote djy_0123... --yes",
    "rollback": "galon rollback --yes",
    "domains": "galon domains check acme.com",
    "domains list": "galon domains list",
    "domains orders": "galon domains orders",
    "domains notices": "galon domains notices",
    "domains check": "galon domains check acme.com",
    "domains quote": "galon domains quote acme.com --operation create --period 1",
    "domains quote-get": "galon domains quote-get dqt_0123...",
    "storage": "galon storage put bkt_0123... ./dist/index.html",
    "storage buckets": "galon storage buckets",
    "storage create-bucket": "galon storage create-bucket assets --placement eu",
    "storage objects": "galon storage objects bkt_0123...",
    "storage info": "galon storage info obj_0123...",
    "storage usage": "galon storage usage",
    "storage put": "galon storage put bkt_0123... ./logo.png --key img/logo.png",
    "storage rm": "galon storage rm obj_0123... --yes",
    "call": "galon call list_buckets --param limit=10",
    "actions": "galon actions --service storage",
    "doctor": "galon doctor",
    "whoami": "galon whoami",
    "init": "galon init static-site ./my-site",
    "open": "galon open djy_0123... --print",
    "link": "galon link",
    "upgrade": "galon upgrade",
    "completion": "galon completion bash > ~/.local/share/bash-completion/completions/galon",
    "mcp": "galon mcp --client cursor",
    "unlink": "galon unlink",
    "secrets": "galon secrets list",
    "secrets list": "galon secrets list",
    "secrets set": "galon secrets set PAYMENT_KEY           # a secret: you paste it in the console",
    "secrets unset": "galon secrets unset OLD_SETTING --yes",
    "team": "galon team --print",
    "ssh": "galon ssh cin_0123...            # or --print for the command only",
}
#: The help line of the main parser: what the CLI never does.
NO_TELEMETRY = ("Galon CLI collects no telemetry and sends nothing but your own requests to the Galon API "
                "(DO_NOT_TRACK has nothing to turn off). In CI, set GALON_TOKEN (an existing sign-in token) or "
                "GALON_API_KEY.")
APPROVAL_POLL_S = 3
APPROVAL_STATUSES_FINAL = ("approved", "completed", "denied", "failed", "expired", "cancelled")


def command_of(ident):
    """`(service, sub-command)` of a catalogue action: `galon <service> <sub-command>`."""
    action = CATALOGUE.ACTIONS[ident]
    # The command says « git », never the name of the hosting company (the action id keeps its contract name, for
    # `galon call`).
    return action["service"], ident.replace("_", "-").replace("github", "git")


def _option(name):
    return "--" + name.replace("_", "-")


def example_of(ident):
    action = CATALOGUE.ACTIONS[ident]
    service, sub = command_of(ident)
    words = ["galon", service, sub] + ["<%s>" % p for p in action["path_params"]]
    if action["body"] and action["method"] in ("POST", "PUT", "PATCH"):
        words.append("--body '{...}'")
    if action["risk"] in CATALOGUE.CONFIRM_RISKS:
        words.append("--yes")
    return " ".join(words)


def _epilog(text):
    return "example:\n  " + text


# --------------------------------------------------------------------------------------------- parser
def _subparsers(parser):
    for action in parser._actions:  # noqa: SLF001 -- argparse exposes sub-commands only this way
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            return action
    return None


def add_commands(main_parser, top, G):
    """Adds the commands of this module to the `galon` parser (`top`: its sub-parsers action), then an example to the
    help of EVERY command, the existing ones included."""
    main_parser.epilog = (main_parser.epilog or "") + "\n\n" + NO_TELEMETRY
    main_parser.formatter_class = argparse.RawDescriptionHelpFormatter
    cl = top.add_parser("call", aliases=["api"],
                        help="run any action of the Galon API by its name (the same actions as your AI)")
    cl.add_argument("action", help="action name, as listed by galon actions (list_buckets, send_email...)")
    cl.add_argument("--param", action="append", default=[], metavar="NAME=VALUE",
                    help="a path or query value of the action (repeat)")
    _body_options(cl)
    cl.add_argument("--idempotency-key", help="reuse to retry the same write")
    cl.add_argument("--yes", action="store_true", help="confirm an action that spends, deletes, publishes or "
                                                       "changes production")
    _write_options(cl)
    ac = top.add_parser("actions", help="list the actions of the Galon API, and their commands")
    ac.add_argument("--service", help="only this service (%s)" % ", ".join(sorted(services())))
    ac.add_argument("--search", help="only actions whose name or summary contains this text")

    top.add_parser("doctor", help="check this computer, the sign-in and the API, and say what to fix "
                                  "(exit 0: nothing to fix; 1: a check failed)") \
        .add_argument("--offline", action="store_true", help="local checks only, no request")
    top.add_parser("whoami", help="who is signed in: method, project, environment, API address")
    it = top.add_parser("init", help="start a project from a Galon template (%s/%s)"
                        % (TEMPLATES_OWNER, TEMPLATES_REPOSITORY))
    it.add_argument("template", nargs="?", help="template name (galon init --list)")
    it.add_argument("directory", nargs="?", help="folder to create (default: the template name)")
    it.add_argument("--list", action="store_true", help="list the templates, without any request")
    it.add_argument("--ref", default="main", help="branch or tag of the templates repository (default: main)")
    op = top.add_parser("open", help="open the Galon console: a deploy, a job, or the overview")
    op.add_argument("id", nargs="?", help="djy_... (a deploy), a job id, or nothing")
    op.add_argument("--print", action="store_true", help="print the address instead of opening the browser")
    lk = top.add_parser("link", help="link this folder to the signed-in project (.galon/project.json)")
    lk.add_argument("--show", action="store_true", help="show the link of this folder")
    lk.add_argument("--yes", action="store_true", help="replace a link to another project")
    top.add_parser("unlink", help="remove the link of this folder (.galon/project.json)")
    se = top.add_parser("secrets", help="project variables: list, set, unset (a secret is pasted in the console)")
    sec = se.add_subparsers(dest="action", required=True)
    sec.add_parser("list", help="names of the project variables (values are never shown)")
    st = sec.add_parser("set", help="set a variable: a secret opens the console to paste it; --public reads an "
                                    "ordinary value from stdin or a hidden prompt")
    st.add_argument("name")
    st.add_argument("--public", action="store_true", help="an ordinary setting (not a secret)")
    st.add_argument("--print", action="store_true", help="print the console address instead of opening it")
    _write_options(st)
    un = sec.add_parser("unset", help="delete a variable")
    un.add_argument("name")
    un.add_argument("--yes", action="store_true")
    _write_options(un)
    tm = top.add_parser("team", help="members and roles of your organisation (in the console)")
    tm.add_argument("--print", action="store_true", help="print the address instead of opening the browser")
    sh = top.add_parser("ssh", help="connect to a Compute machine with the SSH command the API gives")
    sh.add_argument("instance", help="machine id (galon compute list-compute-instances)")
    sh.add_argument("--print", action="store_true", help="print the ssh command instead of running it")
    ug = top.add_parser("upgrade", help="is a newer galon published where this one was installed from? prints the "
                                        "command to install it")
    ug.add_argument("--channel", choices=sorted(CHANNELS),
                    help="ask this channel instead of the one detected (pip, npm, brew, binary)")
    co = top.add_parser("completion", help="shell completion script (bash, zsh, fish, PowerShell)")
    co.add_argument("shell", choices=SHELLS)
    mc = top.add_parser("mcp", help="connect your AI assistant to Galon (Claude, ChatGPT, Cursor, VS Code)")
    mc.add_argument("--client", choices=MCP_CLIENTS, help="only this client")

    for ident in sorted(CATALOGUE.ACTIONS):
        _add_action(top, ident)
    _add_examples(top)


def _write_options(parser):
    parser.add_argument("--dry-run", action="store_true", help="print the exact request, send nothing")
    parser.add_argument("--wait", action="store_true", help="if a person must approve it: ask, print the approval "
                                                            "link and wait for the decision")
    parser.add_argument("--wait-timeout", type=int, default=900, help="seconds to wait for the approval (max 3600)")


def _body_options(parser, raw=()):
    parser.add_argument("--body", help="JSON body (an object or an array)")
    parser.add_argument("--body-file", help="file with the JSON body ('-' for stdin)")
    if raw:
        parser.add_argument("--content-type", choices=tuple(raw), help="send --body-file as is, with this type")


def services():
    return {a["service"] for a in CATALOGUE.ACTIONS.values()}


def _group(top, service):
    sub = top.choices.get(service)
    if sub is None:
        sub = top.add_parser(service, aliases=["databases"] if service == "backend" else [],
                             help="%s: every action of the API (galon actions --service %s)" % (service, service))
        sub.add_subparsers(dest="action", required=True)
    return _subparsers(sub)


def _add_action(top, ident):
    action = CATALOGUE.ACTIONS[ident]
    service, name = command_of(ident)
    group = _group(top, service)
    if name in group.choices:
        return                                    # a hand-written sub-command keeps its name; galon call still works
    p = group.add_parser(name, help=action["summary"])
    for param in action["path_params"]:
        p.add_argument("path_" + param, metavar=param)
    for param in action["query_params"]:
        p.add_argument(_option(param), dest="query_" + param, metavar="VALUE")
    if action["body"]:
        _body_options(p, action["raw_media"])
    if action["idempotency"] or action["method"] in ("POST", "PUT", "PATCH", "DELETE"):
        p.add_argument("--idempotency-key", help="reuse to retry the same write")
    if action["risk"] in CATALOGUE.CONFIRM_RISKS:
        p.add_argument("--yes", action="store_true", help="confirm (%s)" % action["risk"])
    if action["method"] != "GET":
        _write_options(p)
    p.set_defaults(galon_action=ident)


def _add_examples(top):
    for name, sub in top.choices.items():
        if name == "databases":
            continue                              # the alias shares the parser of backend
        _set_example(sub, EXAMPLES.get(name) or "galon %s --help" % name)
        inner = _subparsers(sub)
        if inner is None:
            continue
        for action_name, leaf in inner.choices.items():
            ident = leaf.get_default("galon_action")
            text = example_of(ident) if ident else EXAMPLES.get("%s %s" % (name, action_name))
            _set_example(leaf, text or "galon %s %s --help" % (name, action_name))


def _set_example(parser, text):
    if not parser.epilog or "example:" not in parser.epilog:
        parser.epilog = ((parser.epilog + "\n\n") if parser.epilog else "") + _epilog(text)
        parser.formatter_class = argparse.RawDescriptionHelpFormatter


def static_left_out(names):
    """PURE: the files of a STATIC site that the API would not publish, as `[(path, reason)]`: the ones it ignores
    (README, *.md, LICENSE, .gitignore, editor files...) and the ones it refuses (a type a static site does not serve,
    such as a .mjs script). Same lists as the server (galon_catalogue.STATIC_*). `_redirects` and `_headers` are kept:
    the API decides them."""
    out = []
    for name in sorted(names):
        parts = name.split("/")
        base = parts[-1].lower()
        suffix = "." + base.rsplit(".", 1)[-1] if "." in base else ""
        if any(p.lower() in CATALOGUE.STATIC_IGNORED_DIRS for p in parts[:-1]):
            out.append((name, "not published on a static site"))
        elif suffix in CATALOGUE.STATIC_PUBLISHABLE:
            continue
        elif base in CATALOGUE.STATIC_IGNORED_NAMES or base.endswith(tuple(CATALOGUE.STATIC_IGNORED_SUFFIXES)) \
                or base.startswith(tuple(CATALOGUE.STATIC_IGNORED_PREFIXES)):
            out.append((name, "not published on a static site"))
        elif suffix == "" and base in ("_redirects", "_headers"):
            continue
        else:
            out.append((name, "a static site does not serve this file type"))
    return out


def deploy_actions():
    """The generated sub-commands of `galon deploy` (never taken for a folder by `galon deploy <folder>`)."""
    return {command_of(i)[1] for i, a in CATALOGUE.ACTIONS.items() if a["service"] == "deploy"}


def command_for(args):
    """The handler of the parsed `args`, or None when the command is not one of this module."""
    if getattr(args, "galon_action", None):
        return cmd_action
    if getattr(args, "command", None) == "secrets":
        return {"list": cmd_secrets_list, "set": cmd_secrets_set, "unset": cmd_secrets_unset}[args.action]
    return {"call": cmd_call, "api": cmd_call, "unlink": cmd_unlink, "team": cmd_team, "ssh": cmd_ssh,
            "actions": cmd_actions, "doctor": cmd_doctor, "whoami": cmd_whoami, "init": cmd_init,
            "open": cmd_open, "link": cmd_link, "upgrade": cmd_upgrade, "completion": cmd_completion,
            "mcp": cmd_mcp}.get(getattr(args, "command", None))


# --------------------------------------------------------------------------------------------- actions
def _json_body(G, args, stdin):
    if getattr(args, "body", None) is not None and getattr(args, "body_file", None):
        raise G.CliError("usage", "Give --body or --body-file, not both.")
    text = getattr(args, "body", None)
    if getattr(args, "body_file", None):
        text = _read_file(G, args.body_file, stdin)
        if getattr(args, "content_type", None):
            return None, (text.encode("utf-8") if isinstance(text, str) else text)
    if text is None:
        return None, None
    try:
        value = json.loads(text)
    except ValueError:
        raise G.CliError("usage", "The body is not valid JSON.") from None
    if not isinstance(value, (dict, list)):
        raise G.CliError("usage", "The body must be a JSON object or array.")
    return value, None


def _read_file(G, path, stdin):
    if path == "-":
        return stdin.read()
    try:
        with open(path, "rb") as f:
            data = f.read(5 * 1024 * 1024 + 1)
    except OSError:
        raise G.CliError("usage", "Cannot read %s." % path) from None
    if len(data) > 5 * 1024 * 1024:
        raise G.CliError("usage", "%s is larger than 5 MiB." % path)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data


def request_of(G, ident, values, body=None, raw=None):
    """The exact request of an action: (method, prefix, path, query, body). Refuses unknown names, missing path
    values and values out of form, before any request."""
    action = CATALOGUE.ACTIONS.get(ident)
    if action is None:
        if ident in CATALOGUE.EXCLUDED:
            raise G.CliError("usage", "%s: %s." % (ident, CATALOGUE.EXCLUDED[ident]))
        raise G.CliError("usage", "Unknown action %s: run galon actions." % str(ident)[:80])
    if not action["json"]:
        raise G.CliError("usage", "%s does not take or return JSON: call %s %s over HTTP."
                         % (ident, action["method"], action["path"]))
    known = set(action["path_params"]) | set(action["query_params"])
    unknown = sorted(set(values) - known)
    if unknown:
        raise G.CliError("usage", "Unknown parameter %s; %s takes: %s." % (
            unknown[0][:60], ident, ", ".join(sorted(known)) or "nothing"))
    path = action["path"]
    for name in action["path_params"]:
        value = values.get(name)
        if value is None:
            raise G.CliError("usage", "%s is required." % name)
        if not _SEGMENT.fullmatch(value):
            raise G.CliError("usage", "%s has an invalid format." % name)
        path = path.replace("{%s}" % name, urlparse.quote(value, safe="@:+~"))
    for name in action["query_params"]:
        if name in values and not _VALUE.fullmatch(values[name]):
            raise G.CliError("usage", "%s has an invalid format." % name)
    if (body is not None or raw is not None) and not action["body"]:
        raise G.CliError("usage", "%s takes no body." % ident)
    if body is None and raw is None and action["body"] and action["method"] in ("POST", "PUT", "PATCH"):
        body = {}
    query = {n: values[n] for n in action["query_params"] if n in values}
    return action["method"], action["prefix"], path, query, body


def _run_action(ctx, ident, values, args):
    G = ctx["G"]
    action = CATALOGUE.ACTIONS.get(ident) or {}
    if action.get("risk") in CATALOGUE.CONFIRM_RISKS and not getattr(args, "yes", False):
        raise G.CliError("usage", "%s %s (%s): add --yes to confirm." % (
            ident, "spends, deletes, publishes or changes production", action.get("risk")))
    body, raw = _json_body(G, args, ctx["stdin"])
    if raw is None and body is None and isinstance(getattr(args, "body_value", None), dict):
        body = args.body_value
    method, prefix, path, query, body = request_of(G, ident, values, body, raw)
    idem = getattr(args, "idempotency_key", None)
    if method in ("POST", "PUT", "PATCH", "DELETE") and (action.get("idempotency") or idem):
        # With --wait, the default key is derived from the request: running it again never makes a second write.
        idem = idem or ("cli-" + _empreinte([ident, values, body]) if getattr(args, "wait", False) else None)
        idem = G._idem(idem)
    if getattr(args, "dry_run", False):
        view = {"dry_run": True, "action": ident, "method": method, "path": prefix + path, "query": query,
                "body": body, "raw_bytes": len(raw) if raw is not None else None, "idempotency_key": idem,
                "risk": action.get("risk")}
        return view, lambda out: (print("%s %s%s%s" % (method, prefix, path, ("?" + urlparse.urlencode(query))
                                                       if query else ""), file=out),
                                  print(json.dumps(body, indent=2, ensure_ascii=False), file=out)
                                  if body is not None else None,
                                  print("(dry run: nothing was sent)", file=out))
    api = ctx["api"]()
    try:
        value = api.call(method, path, query=query or None, body=body, raw=raw,
                         content_type=getattr(args, "content_type", None), idempotency_key=idem, prefix=prefix)
    except G.CliError as e:
        if e.code != "approval_required":
            raise
        value = approval(ctx, api, e, ident, values, body, idem)
    return value, lambda out: print(json.dumps(value, indent=2, ensure_ascii=False), file=out)


def approval_request(error, ident, values, body, idem):
    """PURE: the `POST /approvals` body for a refused write: the dedicated act named by the API, or the generic
    `api.call` act (operation and parameters, exactly what the AI would send)."""
    detail = (error.body or {}).get("detail") if isinstance(error.body, dict) else None
    act = detail.get("approval_action") if isinstance(detail, dict) else None
    ready = detail.get("request_approval") if isinstance(detail, dict) else None
    if isinstance(ready, dict) and isinstance(ready.get("action"), str):
        return {"action": ready["action"], "input": ready.get("input") or {}}
    if isinstance(act, str) and act and act != "api.call":
        return {"action": act, "input": body if isinstance(body, dict) else {}}
    params = dict(values)
    if body is not None:
        params["body"] = body
    entry = {"operation_id": ident, "params": params}
    if idem:
        entry["idempotency_key"] = idem
    return {"action": "api.call", "input": entry}


#: Transient failures while asking or waiting (network, 5xx, rate limit): a few tries, with a growing pause.
RETRY_PAUSES_S = (2, 5, 10)


def _with_retries(ctx, call):
    G = ctx["G"]
    for pause in RETRY_PAUSES_S + (None,):
        try:
            return call()
        except G.CliError as e:
            if pause is None or e.exit_name not in ("network", "unavailable", "rate_limited"):
                raise
            ctx["sleep"](pause)
    raise AssertionError("unreachable")


def _empreinte(value):
    import hashlib
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()[:40]


def approval(ctx, api, error, ident, values, body, idem):
    """A person must approve this write. Without --wait: the refusal says how. With --wait: the approval is asked,
    its console link printed, and the decision awaited (the approved call runs once, on the server)."""
    G, args = ctx["G"], ctx["args"]
    if not getattr(args, "wait", False):
        raise G.CliError("auth", "A person must approve this action: rerun with --wait to ask for it and get the "
                         "approval link.", status=error.status, code=error.code, body=error.body)
    demand = approval_request(error, ident, values, body, idem)
    # A stable key (the request itself): running the same command again finds the SAME approval, never a second one.
    key = "approval-" + _empreinte(demand)
    pending = _with_retries(ctx, lambda: api.call("POST", "/approvals", body=demand, prefix="/api/galon/v1",
                                                  idempotency_key=key))
    ident_approval = pending.get("id")
    link = pending.get("console_url") or (pending.get("next_action") or {}).get("console_url")
    print("Approval needed: open %s and approve (waiting...)" % (link or "the Galon console"),
          file=ctx.get("stderr") or sys.stderr)
    if not isinstance(ident_approval, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", ident_approval):
        raise G.CliError("unavailable", "The approval was not created.")
    limit = max(10, min(int(getattr(args, "wait_timeout", 900) or 900), 3600))
    waited, state = 0, pending
    while state.get("status") not in APPROVAL_STATUSES_FINAL and waited < limit:
        ctx["sleep"](APPROVAL_POLL_S)
        waited += APPROVAL_POLL_S
        state = _with_retries(ctx, lambda: api.call("GET", "/approvals/" + ident_approval, prefix="/api/galon/v1"))
    status = state.get("status")
    if status in ("approved", "completed"):
        return state
    if status in ("denied", "cancelled"):
        raise G.CliError("auth", "The approval was refused.", code="approval_denied", body=state)
    if status in ("failed", "expired"):
        raise G.CliError("api_error", "The approved action did not complete (%s)." % status, body=state)
    raise G.CliError("conflict", "Still waiting for the approval after %d s: %s" % (limit, link or ident_approval))


def cmd_action(ctx):
    args = ctx["args"]
    ident = args.galon_action
    action = CATALOGUE.ACTIONS[ident]
    values = {}
    for name in action["path_params"]:
        values[name] = getattr(args, "path_" + name)
    for name in action["query_params"]:
        if getattr(args, "query_" + name, None) is not None:
            values[name] = getattr(args, "query_" + name)
    return _run_action(ctx, ident, values, args)


def cmd_call(ctx):
    G, args = ctx["G"], ctx["args"]
    values = {}
    for item in args.param:
        name, sep, value = item.partition("=")
        if not sep or not name:
            raise G.CliError("usage", "--param takes NAME=VALUE (got %s)." % item[:60])
        values[name] = value
    if args.action in CATALOGUE.ACTIONS and CATALOGUE.ACTIONS[args.action]["raw_media"]:
        args.content_type = None
    return _run_action(ctx, args.action, values, args)


def cmd_actions(ctx):
    args = ctx["args"]
    rows = []
    for ident in sorted(CATALOGUE.ACTIONS):
        a = CATALOGUE.ACTIONS[ident]
        if args.service and a["service"] != args.service:
            continue
        if args.search and args.search.lower() not in (ident + " " + a["summary"]).lower():
            continue
        service, sub = command_of(ident)
        rows.append({"action": ident, "service": service, "command": "galon %s %s" % (service, sub),
                     "risk": a["risk"], "summary": a["summary"]})
    view = {"actions": rows, "count": len(rows)}
    return view, lambda out: ctx["G"].table(rows, ["action", "command", "risk"], out)


# --------------------------------------------------------------------------------------------- secrets, team, ssh
_NAME = re.compile(r"^[A-Z_][A-Z0-9_]{0,127}$")


def _variable_name(G, name):
    if not _NAME.fullmatch(name or ""):
        raise G.CliError("usage", "A variable name is upper case letters, digits and _ (got %s)." % (name or "")[:60])
    return name


def cmd_secrets_list(ctx):
    value = ctx["api"]().call("GET", "/functions/variables")
    rows = value.get("variables") if isinstance(value.get("variables"), list) else value.get("items") or []
    shown = [{k: r.get(k) for k in ("name", "secret", "revision", "updated_at")} for r in rows if isinstance(r, dict)]
    return value, lambda out: ctx["G"].table(shown, ["name", "secret", "revision", "updated_at"], out)


def cmd_secrets_set(ctx):
    G, args = ctx["G"], ctx["args"]
    name = _variable_name(G, args.name)
    if not args.public:
        # A secret never travels through a command line or an AI (project_secret_human_only): the person pastes it.
        tools = ctx["api"]().call("GET", "/tools")
        url = "%s/projects/%s?tab=variables&name=%s" % (console_base(G, ctx["env"]), urlparse.quote(
            str(tools.get("project_id") or ""), safe=""), urlparse.quote(name, safe=""))
        opened = False if args.print or args.dry_run else bool((ctx.get("browser") or _browser)(url))
        view = {"secret": True, "name": name, "console_url": url, "opened": opened}
        return view, lambda out: print("Paste the value of %s in the console: %s" % (name, url), file=out)
    stdin = ctx["stdin"]
    if hasattr(stdin, "isatty") and stdin.isatty():
        text = ctx["getpass"]("Value of %s (hidden): " % name)
    else:
        text = (stdin.readline() or "").rstrip("\n")
    args.body_value = {"value": text, "secret": False}
    return _run_action(ctx, "set_project_variable", {"name": name}, args)


def cmd_secrets_unset(ctx):
    G, args = ctx["G"], ctx["args"]
    return _run_action(ctx, "delete_project_variable", {"name": _variable_name(G, args.name)}, args)


def cmd_team(ctx):
    G, args = ctx["G"], ctx["args"]
    url = console_base(G, ctx["env"]) + "/team"
    opened = False if args.print else bool((ctx.get("browser") or _browser)(url))
    view = {"url": url, "opened": opened,
            "note": "Members and roles are managed in the console; the API has no member route for keys or apps."}
    return view, lambda out: (print(url, file=out), print(view["note"], file=out))


_SSH_HOST = re.compile(r"^[A-Za-z0-9.:-]{1,253}$")
_SSH_USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def ssh_argv(G, instance):
    """PURE: the ssh arguments of the first access the API gives (relay, then IPv6), checked field by field."""
    view = instance.get("instance") if isinstance(instance.get("instance"), dict) else instance
    for access in view.get("ssh") or ():
        if not isinstance(access, dict):
            continue
        host, user, port = access.get("host"), access.get("user"), access.get("port")
        if isinstance(host, str) and _SSH_HOST.fullmatch(host) and isinstance(user, str) \
                and _SSH_USER.fullmatch(user) and isinstance(port, int) and not isinstance(port, bool) \
                and 0 < port < 65536 and not host.startswith("-"):
            return ["ssh", "-p", str(port), "%s@%s" % (user, host)]
    raise G.CliError("conflict", "This machine has no SSH access yet (starting, stopped, or being set up).")


def cmd_ssh(ctx):
    G, args = ctx["G"], ctx["args"]
    value = ctx["api"]().call("GET", "/compute/instances/" + G._segment(args.instance))
    argv = ssh_argv(G, value)
    view = {"command": " ".join(argv), "argv": argv}
    if args.print or args.json:
        return view, lambda out: print(view["command"], file=out)
    runner = ctx.get("exec") or (lambda a: os.execvp(a[0], a))
    runner(argv)
    return view, lambda out: None


def cmd_unlink(ctx):
    path = os.path.join(os.getcwd(), LINK_DIR, LINK_FILE)
    removed = os.path.exists(path)
    if removed:
        os.unlink(path)
    view = {"unlinked": True, "removed": removed, "link": path}
    return view, lambda out: print("Unlinked." if removed else "This folder was not linked.", file=out)


# --------------------------------------------------------------------------------------------- whoami, doctor
def _signed_in(G, env):
    if (env.get(G.TOKEN_ENV) or "").strip():
        return "token (%s)" % G.TOKEN_ENV
    if (env.get(G.KEY_ENV) or "").strip():
        return "key (%s)" % G.KEY_ENV
    try:
        creds = G.load_credentials(env)
    except G.CliError:
        return "unreadable"
    if creds.get("format") == "galon.cli.oauth.v1":
        return "browser"
    if creds.get("api_key"):
        return "key (stored)"
    return None


def cmd_whoami(ctx):
    G, env = ctx["G"], ctx["env"]
    method = _signed_in(G, env)
    if method is None:
        raise G.CliError("not_logged_in", "Not logged in: run galon login (or set %s)." % G.KEY_ENV)
    tools = ctx["api"]().call("GET", "/tools")
    view = {"signed_in": True, "method": method, "project_id": tools.get("project_id"),
            "environment": tools.get("environment"), "api": G.resolve_base(ctx["args"], env)}
    return view, lambda out: G.pairs([("Signed in", method), ("Project", view["project_id"]),
                                      ("Environment", view["environment"]), ("API", view["api"])], out)


def cmd_doctor(ctx):
    G, env, args = ctx["G"], ctx["env"], ctx["args"]
    checks = []

    def check(name, status, detail):
        checks.append({"check": name, "status": status, "detail": detail})

    check("python", "ok" if sys.version_info >= (3, 9) else "fail", "%d.%d" % sys.version_info[:2])
    check("galon", "ok", G.VERSION)
    folder = G.config_dir(env)
    path = G.credentials_path(env)
    if os.path.exists(path) and os.name != "nt":
        mode = stat.S_IMODE(os.stat(path).st_mode)
        check("credentials file", "ok" if not mode & 0o077 else "fail",
              "%s (%o)%s" % (path, mode, "" if not mode & 0o077 else ": run chmod 600 on it, or galon login again"))
    else:
        check("credentials file", "ok" if os.path.exists(path) else "warn",
              path if os.path.exists(path) else "none in %s" % folder)
    method = _signed_in(G, env)
    check("sign-in", "ok" if method and method != "unreadable" else ("fail" if method else "warn"),
          method or "not signed in: run galon login")
    try:
        base = G.resolve_base(args, env)
        check("api address", "ok", base)
    except G.CliError as e:
        base = None
        check("api address", "fail", e.message)
    if base and not args.offline:
        if method and method != "unreadable":
            try:
                tools = ctx["api"]().call("GET", "/tools")
                check("api", "ok", "project %s (%s)" % (tools.get("project_id"), tools.get("environment")))
            except G.CliError as e:
                check("api", "fail" if e.exit_name == "auth" else "warn",
                      "%s%s" % (e.message, ": run galon login again" if e.exit_name == "auth" else ""))
        else:
            check("api", *_reachable(ctx, base + "/v1/tools"))
    failed = [c for c in checks if c["status"] == "fail"]
    if failed:
        ctx["exit_override"] = "api_error"          # exit 1: a check failed (2 stays "usage")
    view = {"ok": not failed, "checks": checks}
    return view, lambda out: G.table(checks, ["check", "status", "detail"], out)


def _reachable(ctx, url):
    opener = ctx["opener"] or urlrequest.urlopen
    req = urlrequest.Request(url, method="GET", headers={"Accept": "application/json",
                                                         "User-Agent": "galon-cli/" + ctx["G"].VERSION})
    try:
        with opener(req, timeout=10) as resp:
            return "ok", "reachable (%s)" % resp.status
    except urlerror.HTTPError as e:
        return "ok", "reachable (%s without sign-in)" % e.code
    except (urlerror.URLError, OSError, ValueError) as e:
        return "warn", "cannot reach the API (%s)" % type(e).__name__


# --------------------------------------------------------------------------------------------- init
def cmd_init(ctx):
    G, args = ctx["G"], ctx["args"]
    if args.list or not args.template:
        rows = [{"template": k, "description": v} for k, v in TEMPLATES.items()]
        view = {"templates": rows, "repository": "%s/%s" % (TEMPLATES_OWNER, TEMPLATES_REPOSITORY)}
        if not args.list and not args.template:
            raise G.CliError("usage", "Name a template: %s (galon init --list)." % ", ".join(TEMPLATES))
        return view, lambda out: G.table(rows, ["template", "description"], out)
    if args.template not in TEMPLATES:
        raise G.CliError("usage", "Unknown template %s: %s." % (args.template[:60], ", ".join(TEMPLATES)))
    if not _REF.fullmatch(args.ref) or ".." in args.ref:
        raise G.CliError("usage", "Invalid --ref.")
    target = os.path.abspath(args.directory or args.template)
    if os.path.exists(target) and (not os.path.isdir(target) or os.listdir(target)):
        raise G.CliError("conflict", "%s exists and is not empty." % target)
    url = TEMPLATE_ARCHIVE % (TEMPLATES_OWNER, TEMPLATES_REPOSITORY, urlparse.quote(args.ref, safe="/"))
    data = _download(ctx, url, MAX_TEMPLATE_BYTES, "templates repository")
    files = template_files(G, data, args.template)
    os.makedirs(target, exist_ok=True)
    root = os.path.realpath(target)
    for name in files:
        dest = os.path.realpath(os.path.join(root, *name.split("/")))
        if os.path.commonpath([root, dest]) != root or dest == root:
            raise G.CliError("api_error", "The template has a file outside its folder: refused.")
    for name, content in sorted(files.items()):
        dest = os.path.join(root, *name.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "xb") as f:
            f.write(content)
    view = {"template": args.template, "directory": target, "files": sorted(files)}
    return view, lambda out: (G.pairs([("Template", args.template), ("Created", target),
                                       ("Files", len(files))], out),
                              print("Next: cd %s && galon deploy ." % os.path.relpath(target), file=out))


def _download(ctx, url, maximum, label):
    G = ctx["G"]
    opener = ctx["opener"] or urlrequest.urlopen
    req = urlrequest.Request(url, method="GET", headers={"User-Agent": "galon-cli/" + G.VERSION})
    try:
        with opener(req, timeout=G.TIMEOUT_S) as resp:
            data = resp.read(maximum + 1)
    except urlerror.HTTPError as e:
        raise G.CliError("not_found" if e.code == 404 else "unavailable",
                         "The %s answered %s." % (label, e.code)) from None
    except (urlerror.URLError, OSError, ValueError) as e:
        raise G.CliError("network", "Cannot reach the %s (%s)." % (label, type(e).__name__)) from None
    if len(data) > maximum:
        raise G.CliError("api_error", "The download is larger than %d MiB." % (maximum // (1024 * 1024)))
    return data


_RESERVED = re.compile(r"^(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?$", re.I)
_PORTABLE = re.compile(r"^[^<>:\"|?*\x00-\x1f\\]{1,255}$")


def _portable(name):
    """PURE: a relative path every system can create safely: no drive letter, no `:`, no reserved Windows name, no
    trailing dot or space, no `..`."""
    for part in name.split("/"):
        if part in ("", ".", "..") or not _PORTABLE.fullmatch(part) or _RESERVED.fullmatch(part) \
                or part.endswith((".", " ")):
            return False
    return True


def template_files(G, data, template):
    """PURE: `{relative path: bytes}` of the `template` folder of the repository archive (tar.gz). Only regular
    files, no absolute path, no `..`, bounded; anything else refuses the whole archive."""
    try:
        archive = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    except (tarfile.TarError, OSError, EOFError):
        raise G.CliError("api_error", "The templates archive is unreadable.") from None
    files, total = {}, 0
    with archive:
        for member in archive:
            parts = member.name.split("/")
            if member.name.startswith("/") or "\\" in member.name or any(p in ("..",) for p in parts):
                raise G.CliError("api_error", "The templates archive has an unsafe entry.")
            if len(parts) < 3 or parts[1] != template or member.isdir():
                if member.issym() or member.islnk() or member.isdev():
                    if len(parts) >= 2 and parts[1] == template:
                        raise G.CliError("api_error", "The template has a link or a device: refused.")
                continue
            if not member.isfile():
                raise G.CliError("api_error", "The template has a link or a device: refused.")
            if member.size > MAX_TEMPLATE_FILE_BYTES or len(files) >= MAX_TEMPLATE_FILES:
                raise G.CliError("api_error", "The template is too large.")
            name = "/".join(p for p in parts[2:] if p not in ("", "."))
            if not name:
                continue
            if not _portable(name):
                raise G.CliError("api_error", "The template has a file name that is not safe on every system.")
            content = archive.extractfile(member).read()
            total += len(content)
            if total > MAX_TEMPLATE_BYTES:
                raise G.CliError("api_error", "The template is too large.")
            files[name] = content
    if not files:
        raise G.CliError("not_found", "Template %s not found in the repository." % template)
    return files


# --------------------------------------------------------------------------------------------- open, link
def console_base(G, env):
    base = (env.get(CONSOLE_ENV) or CONSOLE_DEFAULT).rstrip("/")
    parts = urlparse.urlsplit(base)
    if parts.scheme != "https" and not (parts.scheme == "http" and G._loopback(parts.hostname or "")):
        raise G.CliError("usage", "%s must be an https address." % CONSOLE_ENV)
    return base


def cmd_open(ctx):
    G, args = ctx["G"], ctx["args"]
    base = console_base(G, ctx["env"])
    if not args.id:
        url = base + "/"
    elif args.id.startswith("djy_"):
        url = base + "/services/deploy?journey=" + urlparse.quote(G._segment(args.id), safe="")
    elif args.id.startswith("rti_"):
        url = base + "/services/deploy"
    else:
        url = base + "/jobs/" + urlparse.quote(G._segment(args.id), safe="")
    opened = False
    if not args.print:
        opened = bool((ctx.get("browser") or _browser)(url))
    view = {"url": url, "opened": opened}
    return view, lambda out: print(url if args.print or not opened else "Opened %s" % url, file=out)


def _browser(url):
    import webbrowser
    try:
        return webbrowser.open(url)
    except Exception:  # noqa: BLE001 -- no browser: the address is printed
        return False


def cmd_link(ctx):
    G, args = ctx["G"], ctx["args"]
    path = os.path.join(os.getcwd(), LINK_DIR, LINK_FILE)
    current = None
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                current = json.load(f)
        except (OSError, ValueError):
            current = None
    if args.show:
        if not isinstance(current, dict):
            raise G.CliError("not_found", "This folder is not linked: run galon link.")
        return current, lambda out: G.pairs([("Project", current.get("project_id")),
                                             ("Environment", current.get("environment")), ("Link", path)], out)
    tools = ctx["api"]().call("GET", "/tools")
    value = {"project_id": tools.get("project_id"), "environment": tools.get("environment")}
    if isinstance(current, dict) and current.get("project_id") not in (None, value["project_id"]) and not args.yes:
        raise G.CliError("conflict", "This folder is linked to project %s: add --yes to replace the link."
                         % current.get("project_id"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2)
        f.write("\n")
    view = dict(value, link=path)
    return view, lambda out: G.pairs([("Linked", path), ("Project", value["project_id"]),
                                      ("Environment", value["environment"])], out)


# --------------------------------------------------------------------------------------------- upgrade
def _version_tuple(text):
    return tuple(int(x) for x in re.findall(r"\d+", str(text))[:3])


def _path_parts(executable):
    path = executable or sys.executable or ""
    try:
        path = os.path.realpath(path) if executable is None else path
    except (OSError, ValueError):
        pass
    return os.path.normcase(path).replace("\\", "/").split("/")


def _installed_by_npm(executable=None, frozen=None):
    """True for the standalone binary that npm installed (.../node_modules/@galon-ai/cli-<target>/bin/galon)."""
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return False
    parts = _path_parts(executable)
    return any(parts[i] == "node_modules" and parts[i + 1] == "@galon-ai" and parts[i + 2].startswith("cli-")
               for i in range(len(parts) - 2))


def _installed_by_brew(executable=None, frozen=None):
    """True for the standalone binary that Homebrew installed (<prefix>/Cellar/galon/<version>/bin/galon)."""
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return False
    parts = [p.lower() for p in _path_parts(executable)]
    return any(parts[i] == "cellar" and parts[i + 1] == "galon" for i in range(len(parts) - 1))


def install_channel(executable=None, frozen=None):
    """PURE given its arguments: `pip` (the Python package), `npm`, `brew`, or `binary` (any other standalone binary:
    a GitHub release archive, winget)."""
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return "pip"
    if _installed_by_npm(executable, frozen):
        return "npm"
    if _installed_by_brew(executable, frozen):
        return "brew"
    return "binary"


def upgrade_channels(executable=None, frozen=None):
    """The one command that upgrades THIS copy, by the channel that installed it."""
    return [CHANNELS[install_channel(executable, frozen)][1]]


def _binary_target():
    """`linux-x64`, `darwin-arm64`, `win32-x64`... the release archive of this machine, or None."""
    system = {"linux": "linux", "darwin": "darwin", "win32": "win32"}.get(sys.platform)
    machine = platform.machine().lower()
    cpu = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    return "%s-%s" % (system, cpu) if system and cpu else None


_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _released(value):
    """A plain X.Y.Z (never a pre-release such as 0.0.0-stage), or None."""
    value = str(value or "").strip()
    if value.startswith("v"):
        value = value[1:]
    return value if _SEMVER.fullmatch(value) else None


def latest_of(channel, fetch, target=None):
    """PURE given `fetch(url, maximum, label) -> bytes`: the latest version that THIS channel can install, or None
    when the channel publishes none. Never a version of another channel."""
    if channel == "pip":
        info = json.loads(fetch(PYPI_JSON, 4 * 1024 * 1024, "package index (PyPI)").decode("utf-8"))["info"]
        return _released(info["version"])
    if channel == "npm":
        return _released(json.loads(fetch(NPM_LATEST, 1024 * 1024, "npm registry").decode("utf-8"))["version"])
    if channel == "brew":
        text = fetch(BREW_FORMULA, 256 * 1024, "Homebrew tap").decode("utf-8")
        found = re.search(r'^\s*version\s+"([^"]+)"\s*$', text, re.M)
        return _released(found.group(1)) if found else None
    release = json.loads(fetch(GITHUB_LATEST, 1024 * 1024, "releases page").decode("utf-8"))
    if release.get("draft") or release.get("prerelease"):
        return None
    version = _released(release.get("tag_name"))
    if version and target:
        wanted = "galon-%s-%s.%s" % (version, target, "zip" if target.startswith("win32") else "tar.gz")
        if wanted not in {str(a.get("name")) for a in release.get("assets") or [] if isinstance(a, dict)}:
            return None                                    # the release exists, but not yet the archive of this machine
    return version


def cmd_upgrade(ctx):
    G = ctx["G"]
    args = ctx["args"]
    channel = getattr(args, "channel", None) or install_channel()
    source, command = CHANNELS[channel]
    try:
        latest = latest_of(channel, lambda url, maximum, label: _download(ctx, url, maximum, label),
                           _binary_target() if channel == "binary" else None)
    except (ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError):
        raise G.CliError("unavailable", "The %s answered without a version." % source) from None
    newer = latest is not None and _version_tuple(latest) > _version_tuple(G.VERSION)
    commands = [command]
    view = {"current": G.VERSION, "latest": latest, "up_to_date": not newer, "channel": channel, "source": source,
            "commands": commands}

    def human(out):
        if newer:
            print("galon %s is available on %s (you have %s). Upgrade with:" % (latest, source, G.VERSION), file=out)
            for c in commands:
                print("  " + c, file=out)
        else:
            print("galon %s is up to date (%s)." % (G.VERSION, source), file=out)
    return view, human


# --------------------------------------------------------------------------------------------- completion
def _tree(G):
    top = _subparsers(G.parser())
    tree = {}
    for name, sub in top.choices.items():
        inner = _subparsers(sub)
        tree[name] = sorted(inner.choices) if inner else []
    return tree


def completion_script(G, shell):
    tree = _tree(G)
    names = " ".join(sorted(tree))
    if shell == "bash":
        cases = "\n".join("    %s) words=\"%s\" ;;" % (n, " ".join(s)) for n, s in sorted(tree.items()) if s)
        return ("# galon completion for bash: source it, or put it in your bash-completion folder\n"
                "_galon() {\n  local cur=${COMP_WORDS[COMP_CWORD]} words\n"
                "  if [ \"$COMP_CWORD\" -eq 1 ]; then words=\"%s\"\n  else\n  case \"${COMP_WORDS[1]}\" in\n%s\n"
                "    *) words=\"\" ;;\n  esac\n  fi\n"
                "  COMPREPLY=( $(compgen -W \"$words --help --json\" -- \"$cur\") )\n}\n"
                "complete -o default -F _galon galon\n" % (names, cases))
    if shell == "zsh":
        cases = "\n".join("    %s) compadd -- %s ;;" % (n, " ".join(s)) for n, s in sorted(tree.items()) if s)
        return ("#compdef galon\n# galon completion for zsh: put it in a folder of your $fpath as _galon\n"
                "_galon() {\n  if (( CURRENT == 2 )); then compadd -- %s; return; fi\n"
                "  case $words[2] in\n%s\n  esac\n}\n_galon \"$@\"\n" % (names, cases))
    if shell == "fish":
        lines = ["# galon completion for fish: save as ~/.config/fish/completions/galon.fish",
                 "complete -c galon -f -n '__fish_use_subcommand' -a '%s'" % names]
        lines += ["complete -c galon -f -n '__fish_seen_subcommand_from %s' -a '%s'" % (n, " ".join(s))
                  for n, s in sorted(tree.items()) if s]
        return "\n".join(lines) + "\n"
    cases = "\n".join("        '%s' { @(%s) }" % (n, ", ".join("'%s'" % x for x in s))
                      for n, s in sorted(tree.items()) if s)
    return ("# galon completion for PowerShell: add it to your $PROFILE\n"
            "Register-ArgumentCompleter -Native -CommandName galon -ScriptBlock {\n"
            "    param($wordToComplete, $commandAst, $cursorPosition)\n"
            "    $words = $commandAst.CommandElements | ForEach-Object { $_.ToString() }\n"
            "    $choices = if ($words.Count -le 1 -or ($words.Count -eq 2 -and $wordToComplete)) { @(%s) } else { switch ($words[1]) {\n%s\n"
            "        default { @() } } }\n"
            "    $choices | Where-Object { $_ -like \"$wordToComplete*\" } | ForEach-Object {\n"
            "        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_) }\n}\n"
            % (", ".join("'%s'" % n for n in sorted(tree)), cases))


def cmd_completion(ctx):
    script = completion_script(ctx["G"], ctx["args"].shell)
    view = {"shell": ctx["args"].shell, "script": script}
    return view, lambda out: out.write(script)


# --------------------------------------------------------------------------------------------- mcp
def mcp_settings(url):
    return {
        "claude": {"title": "Claude (claude.ai, Claude Desktop, Claude Code)",
                   "steps": ["claude.ai or Claude Desktop: Settings > Connectors > Add custom connector, "
                             "URL %s, then sign in with Galon." % url,
                             "Claude Code: claude mcp add --transport http galon %s" % url]},
        "chatgpt": {"title": "ChatGPT",
                    "steps": ["Settings > Apps & Connectors > Create (developer mode), URL %s, "
                              "authentication OAuth, then sign in with Galon." % url]},
        "cursor": {"title": "Cursor", "file": ".cursor/mcp.json",
                   "config": {"mcpServers": {"galon": {"url": url}}}},
        "vscode": {"title": "VS Code", "file": ".vscode/mcp.json",
                   "config": {"servers": {"galon": {"type": "http", "url": url}}}},
    }


def cmd_mcp(ctx):
    G, args = ctx["G"], ctx["args"]
    url = G.resolve_base(args, ctx["env"]) + "/v1/mcp"
    settings = mcp_settings(url)
    chosen = {k: v for k, v in settings.items() if not args.client or k == args.client}
    view = {"url": url, "sign_in": "OAuth in the browser, no key to copy", "clients": chosen}

    def human(out):
        print("Galon MCP server: %s (sign in with Galon in the browser, no key to copy)" % url, file=out)
        for value in chosen.values():
            print("\n%s" % value["title"], file=out)
            for step in value.get("steps", ()):
                print("  " + step, file=out)
            if "config" in value:
                print("  %s:" % value["file"], file=out)
                for line in json.dumps(value["config"], indent=2).splitlines():
                    print("    " + line, file=out)
    return view, human
