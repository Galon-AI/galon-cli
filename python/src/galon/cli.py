"""``galon`` command line.

    export GALON_API_KEY=gln_test_...        # the key is read from the environment, never from argv
    galon login
    galon project current
    galon builds create --plan-file build.json --idempotency-key build-42
    galon domains list
    galon deploy list                        # preview deploys of the key's project
    galon deploy logs djy_...                # build log ; galon logs rti_... for a running site
    galon deploy promote djy_... --yes       # live key ; galon deploy rollback --yes to go back

Output is JSON on stdout; errors go to stderr with exit code 1 (API), 2 (usage), or 3 when a
requested capability has not been published yet.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TextIO

from . import Galon, GalonError, verify_webhook

KEY_ENV = "GALON_API_KEY"
WEBHOOK_SECRET_ENV = "GALON_WEBHOOK_SECRET"
MAX_PLAN_BYTES = 128 * 1024
MAX_ESTIMATE_BYTES = 16 * 1024
MAX_PREPARATION_BYTES = 64 * 1024

UNPUBLISHED = {
    "secrets": "No developer secret-store route is published yet.",
}
#: Deploy (D-04CI lot 8) : the key routes `/deploy/journeys`, `/deploy/runtime/{id}/logs`, `/deploy/env` and
#: `/deploy/production/*` are in the OpenAPI contract. They answer only when Deploy is enabled for the account.
DEPLOY_LIMIT_MAX = 100
RUNTIME_LINES_MAX = 1000


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="galon", description="Galon Cloud from the command line. "
                                "The API key is read from GALON_API_KEY only.")
    p.add_argument("--base-url", help="API base URL (default: GALON_BASE_URL or https://api.galon.ai/v1)")
    p.add_argument("--project", help="project id for project-scoped commands (default: GALON_PROJECT_ID)")
    top = p.add_subparsers(dest="group", required=True)

    top.add_parser("login", help="verify GALON_API_KEY without storing it")
    project = top.add_parser("project", help="project bound to the current API key").add_subparsers(
        dest="action", required=True)
    project.add_parser("current")
    top.add_parser("capabilities", help="list tools allowed for the current key")

    builds = top.add_parser("builds", help="build jobs and their artifacts").add_subparsers(
        dest="action", required=True)
    build_create = builds.add_parser("create", help="submit a JSON build plan")
    build_create.add_argument("--plan-file", required=True, help="JSON object file ('-' for stdin, max 128 KiB)")
    build_create.add_argument("--idempotency-key", required=True)
    builds.add_parser("get").add_argument("id")
    builds.add_parser("cancel").add_argument("id")
    builds.add_parser("artifacts").add_argument("id")

    deploy = top.add_parser("deploy", help="preview deploys, build logs, variables and production").add_subparsers(
        dest="action", required=True)
    deploy_list = deploy.add_parser("list", help="recent preview deploys of the key's project")
    deploy_list.add_argument("--limit", type=int, default=20, help="1 to %d" % DEPLOY_LIMIT_MAX)
    deploy.add_parser("get", help="read a deploy (djy_...)").add_argument("id")
    deploy_logs = deploy.add_parser("logs", help="build log of a deploy")
    deploy_logs.add_argument("id")
    deploy_logs.add_argument("--after", type=int, default=0, help="first line number to read")
    deploy.add_parser("env", help="variable names; values of public variables only, never a secret")
    deploy.add_parser("status", help="production: release served and previous release")
    deploy_promote = deploy.add_parser("promote", help="a verified preview becomes production (live key)")
    deploy_promote.add_argument("id")
    deploy_promote.add_argument("--yes", action="store_true", help="confirm: production domains change")
    deploy.add_parser("rollback", help="production goes back to the previous release (live key)").add_argument(
        "--yes", action="store_true", help="confirm: production domains change")
    logs = top.add_parser("logs", help="runtime log of a server-rendered site instance (rti_...)")
    logs.add_argument("instance")
    logs.add_argument("--lines", type=int, default=200, help="1 to %d" % RUNTIME_LINES_MAX)

    for capability in UNPUBLISHED:
        status = top.add_parser(capability, help="report whether this capability is published").add_subparsers(
            dest="action", required=True)
        status.add_parser("status")

    costs = top.add_parser("costs", help="recognized project spend and measurement coverage").add_subparsers(
        dest="action", required=True)
    costs.add_parser("status")
    usage = top.add_parser("usage", help="recorded technical usage; never an invoice").add_subparsers(
        dest="action", required=True)
    usage.add_parser("status")
    limits = top.add_parser("limits", help="project spending and quantity limits").add_subparsers(
        dest="action", required=True)
    limits.add_parser("status")
    estimates = top.add_parser("estimates", help="price a solution without reserving or executing").add_subparsers(
        dest="action", required=True)
    estimate_create = estimates.add_parser("create", help="submit a bounded JSON estimate request")
    estimate_create.add_argument("--request-file", required=True,
                                 help="JSON object file ('-' for stdin, max 16 KiB)")
    preparations = top.add_parser("preparations", help="persist a sealed estimate without executing").add_subparsers(
        dest="action", required=True)
    preparation_create = preparations.add_parser("create", help="persist a project estimate idempotently")
    preparation_create.add_argument("--estimate-file", required=True,
                                    help="project estimate JSON file ('-' for stdin, max 64 KiB)")
    preparation_create.add_argument("--idempotency-key", required=True)
    preparation_get = preparations.add_parser("get", help="read a sealed project preparation")
    preparation_get.add_argument("id")

    emails = top.add_parser("emails", help="send and read emails").add_subparsers(dest="action", required=True)
    send = emails.add_parser("send", help="send one email")
    send.add_argument("--from", dest="sender", required=True)
    send.add_argument("--to", action="append", required=True, help="repeatable (several: lot A, beta)")
    send.add_argument("--cc", action="append", help="beta, lot A")
    send.add_argument("--bcc", action="append", help="beta, lot A")
    send.add_argument("--subject", required=True)
    send.add_argument("--text")
    send.add_argument("--text-file")
    send.add_argument("--html")
    send.add_argument("--html-file")
    send.add_argument("--reply-to")
    send.add_argument("--tag", action="append", default=[], help="name=value, repeatable")
    send.add_argument("--scheduled-at", help="beta, lot A")
    send.add_argument("--idempotency-key", help="stable key: re-running the command never sends twice")
    get = emails.add_parser("get", help="read one email (beta, lot B; today use: galon jobs get)")
    get.add_argument("id")
    emails.add_parser("list", help="list emails (beta, lot B)")

    jobs = top.add_parser("jobs", help="follow the job behind a send").add_subparsers(dest="action", required=True)
    jobs.add_parser("get").add_argument("id")
    jobs.add_parser("cancel").add_argument("id")

    domains = top.add_parser("domains", help="sending domains (beta, lot D)").add_subparsers(dest="action", required=True)
    domains.add_parser("list")
    domains.add_parser("get").add_argument("id")
    domains.add_parser("verify").add_argument("id")

    keys = top.add_parser("keys", help="API keys of a project").add_subparsers(dest="action", required=True)
    create = keys.add_parser("create", help="create a key (shown once)")
    create.add_argument("--scope", action="append", required=True, help="exact scope, e.g. mail:send; repeatable")
    create.add_argument("--environment", choices=("test", "live"), default="test")
    create.add_argument("--expires-at")
    keys.add_parser("list")
    keys.add_parser("revoke").add_argument("id")

    hooks = top.add_parser("webhooks", help="webhook endpoints").add_subparsers(dest="action", required=True)
    hooks.add_parser("list")
    hc = hooks.add_parser("create")
    hc.add_argument("--url", required=True)
    hc.add_argument("--event", action="append", required=True)
    hooks.add_parser("deliveries")
    hv = hooks.add_parser("verify", help="verify a received payload with GALON_WEBHOOK_SECRET (offline)")
    hv.add_argument("--file", required=True, help="raw body file ('-' for stdin)")
    hv.add_argument("--signature", required=True, help="value of the Galon-Signature header")
    return p


def _refuse_key_in_argv(argv: Sequence[str]) -> Optional[str]:
    for arg in argv:
        low = arg.lower()
        if low.startswith("--api-key") or low.startswith("--key=") or low == "--key" or "gln_live_" in low or "gln_test_" in low:
            return ("Refused: an API key on the command line ends up in shell history and process lists. "
                    "Export it instead: export %s=..." % KEY_ENV)
    return None


def _read(path: Optional[str], stdin: TextIO) -> Optional[str]:
    if not path:
        return None
    if path == "-":
        return stdin.read()
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _read_json_object(path: str, stdin: TextIO, *, maximum: int = MAX_PLAN_BYTES,
                      label: str = "build plan") -> Dict[str, Any]:
    if path == "-":
        raw = stdin.read(maximum + 1)
        if len(raw.encode("utf-8")) > maximum:
            raise ValueError("%s exceeds %d KiB" % (label, maximum // 1024))
    else:
        if os.path.getsize(path) > maximum:
            raise ValueError("%s exceeds %d KiB" % (label, maximum // 1024))
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read(maximum + 1)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError("%s is not valid JSON: %s" % (label, e.msg)) from e
    if not isinstance(value, dict):
        raise ValueError("%s must be a JSON object" % label)
    return value


def _email_params(a: argparse.Namespace, stdin: TextIO) -> Dict[str, Any]:
    tags = {}
    for t in a.tag:
        name, sep, value = t.partition("=")
        if not sep:
            raise ValueError("--tag expects name=value")
        tags[name] = value
    params: Dict[str, Any] = {
        "from": a.sender, "to": a.to, "subject": a.subject, "cc": a.cc, "bcc": a.bcc,
        "text": a.text if a.text is not None else _read(a.text_file, stdin),
        "html": a.html if a.html is not None else _read(a.html_file, stdin),
        "reply_to": a.reply_to, "tags": tags or None, "scheduled_at": a.scheduled_at,
    }
    if not params["text"] and not params["html"]:
        raise ValueError("--text, --text-file, --html or --html-file is required")
    return {k: v for k, v in params.items() if v is not None}


def _dispatch(g: Galon, a: argparse.Namespace, stdin: TextIO) -> Any:
    pid = {"project_id": a.project} if a.project else {}
    table: Dict[tuple, Callable[[], Any]] = {
        ("login", None): lambda: _login(g),
        ("project", "current"): lambda: _current_project(g),
        ("capabilities", None): lambda: g.tools.get(),
        ("costs", "status"): lambda: g.costs.get(),
        ("usage", "status"): lambda: g.metering.get(),
        ("limits", "status"): lambda: g.limits.get(),
        ("estimates", "create"): lambda: g.estimates.create(
            _read_json_object(a.request_file, stdin, maximum=MAX_ESTIMATE_BYTES,
                              label="estimate request")),
        ("preparations", "create"): lambda: g.preparations.create(
            {"estimate": _read_json_object(
                a.estimate_file, stdin, maximum=MAX_PREPARATION_BYTES,
                label="project estimate")}, idempotency_key=a.idempotency_key),
        ("preparations", "get"): lambda: g.preparations.get(a.id),
        ("builds", "create"): lambda: g.builds.create(
            {"plan": _read_json_object(a.plan_file, stdin)}, idempotency_key=a.idempotency_key),
        ("builds", "get"): lambda: g.builds.get(a.id),
        ("builds", "cancel"): lambda: g.builds.cancel(a.id),
        ("builds", "artifacts"): lambda: g.artifacts.list(a.id),
        ("emails", "send"): lambda: g.emails.send(_email_params(a, stdin), idempotency_key=a.idempotency_key),
        ("emails", "get"): lambda: g.emails.get(a.id),
        ("emails", "list"): lambda: g.emails.list(),
        ("jobs", "get"): lambda: g.jobs.get(a.id),
        ("jobs", "cancel"): lambda: g.jobs.cancel(a.id),
        ("domains", "list"): lambda: g.domains.list(),
        ("domains", "get"): lambda: g.domains.get(a.id),
        ("domains", "verify"): lambda: g.domains.verify(a.id),
        ("keys", "create"): lambda: g.api_keys.create(
            {"scopes": a.scope, "environment": a.environment, "expires_at": a.expires_at}, **pid),
        ("keys", "list"): lambda: g.api_keys.list(**pid),
        ("keys", "revoke"): lambda: g.api_keys.remove(a.id, **pid),
        ("webhooks", "list"): lambda: g.webhooks.list(**pid),
        ("webhooks", "create"): lambda: g.webhooks.create({"url": a.url, "events": a.event}, **pid),
        ("webhooks", "deliveries"): lambda: g.webhooks.deliveries(**pid),
        ("deploy", "list"): lambda: g.deployments.list({"limit": _bounded(a.limit, DEPLOY_LIMIT_MAX, "--limit")}),
        ("deploy", "get"): lambda: g.deployments.get(a.id),
        ("deploy", "logs"): lambda: g.deployments.build_logs(a.id, query={"after": _bounded(
            a.after, 999999, "--after", minimum=0)}),
        ("deploy", "env"): lambda: g.deploy.env(),
        ("deploy", "status"): lambda: g.production.status(),
        ("deploy", "promote"): lambda: g.production.promote({"journey_id": _confirmed(a, a.id)}),
        ("deploy", "rollback"): lambda: g.production.rollback() if _confirmed(a, True) else None,
        ("logs", None): lambda: g.deploy.runtime_logs(a.instance, query={"lines": _bounded(
            a.lines, RUNTIME_LINES_MAX, "--lines")}),
    }
    return table[(a.group, getattr(a, "action", None))]()


def _bounded(value: int, maximum: int, name: str, *, minimum: int = 1) -> int:
    if not minimum <= value <= maximum:
        raise ValueError("%s must be between %d and %d" % (name, minimum, maximum))
    return value


def _confirmed(a: argparse.Namespace, value: Any) -> Any:
    if not a.yes:
        raise ValueError("this changes what your production domains serve: add --yes")
    return value


def _login(g: Galon) -> Dict[str, Any]:
    catalog = g.tools.get()
    return {
        "authenticated": True,
        "project_id": catalog.get("project_id"),
        "environment": catalog.get("environment"),
        "capability_count": len(catalog.get("tools", [])),
    }


def _current_project(g: Galon) -> Dict[str, Any]:
    catalog = g.tools.get()
    return {"project_id": catalog.get("project_id"), "environment": catalog.get("environment")}


def main(argv: Optional[Sequence[str]] = None, *, env: Optional[Mapping[str, str]] = None,
         client_factory: Optional[Callable[..., Galon]] = None,
         stdout: TextIO = sys.stdout, stderr: TextIO = sys.stderr, stdin: TextIO = sys.stdin) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    refusal = _refuse_key_in_argv(argv)
    if refusal:
        print(refusal, file=stderr)
        return 2
    try:
        a = _parser().parse_args(argv)
    except SystemExit as e:  # argparse already printed the usage
        return int(e.code or 0)

    try:
        if a.group in UNPUBLISHED:
            print(json.dumps({
                "capability": a.group,
                "available": False,
                "code": "capability_not_published",
                "message": UNPUBLISHED[a.group],
            }, indent=2, ensure_ascii=False), file=stdout)
            return 3
        if a.group == "webhooks" and a.action == "verify":
            secret = (env.get(WEBHOOK_SECRET_ENV) or "").strip()
            if not secret:
                print("Set %s to verify a webhook." % WEBHOOK_SECRET_ENV, file=stderr)
                return 2
            event = verify_webhook(_read(a.file, stdin) or "", signature=a.signature, secret=secret)
            print(json.dumps(event, indent=2, ensure_ascii=False), file=stdout)
            return 0
        key = (env.get(KEY_ENV) or "").strip()
        if not key:
            print("Set %s (export %s=gln_test_...)." % (KEY_ENV, KEY_ENV), file=stderr)
            return 2
        options: Dict[str, Any] = {}
        base = a.base_url or env.get("GALON_BASE_URL")
        if base:
            options["base_url"] = base
        if env.get("GALON_PROJECT_ID"):
            options["project_id"] = env["GALON_PROJECT_ID"]
        g = (client_factory or Galon)(key, **options)
        result = _dispatch(g, a, stdin)
    except GalonError as e:
        print("Error %s (%s): %s" % (e.status if e.status is not None else "-", e.code, e.message), file=stderr)
        return 1
    except (ValueError, OSError) as e:
        print("Error: %s" % e, file=stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False), file=stdout)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
