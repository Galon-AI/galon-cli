"""Galon Mail MCP server (stdio, JSON-RPC 2.0, standard library only).

Client configuration (Claude Desktop, Claude Code, Cursor, ...)::

    {"mcpServers": {"galon-mail": {"command": "galon-mcp",
                                   "env": {"GALON_API_KEY": "gln_test_..."}}}}

The key is read from the environment the client gives the server; no tool takes a key.
Reading tools never send anything. ``send_email`` needs an explicit confirmation:

* when the client supports MCP elicitation, the server asks the human directly;
* otherwise the first call only returns a preview and a single-use ``confirmation_token``
  bound to that exact email; the email leaves only on a second call carrying the token,
  after the user has said yes. Any change to the email invalidates the token.

``GALON_MCP_READ_ONLY=1`` removes the sending tool altogether.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Mapping, Optional, TextIO

from . import VERSION, Galon, GalonError

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TOKEN_TTL_SECONDS = 600

_EMAIL = {"type": "string", "description": "Email address, e.g. ana@example.com"}
_ADDRESSES = {"anyOf": [_EMAIL, {"type": "array", "items": _EMAIL, "minItems": 1}]}
_ID = {"type": "string", "description": "Identifier returned by Galon"}

SEND_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["from", "to", "subject"],
    "properties": {
        "from": dict(_EMAIL, description="Sender on a domain verified in Galon Mail"),
        "to": dict(_ADDRESSES, description="Recipient (several recipients: beta, lot A)"),
        "subject": {"type": "string", "minLength": 1, "maxLength": 200},
        "text": {"type": "string", "description": "Plain-text body (text or html is required)"},
        "html": {"type": "string", "description": "HTML body (text or html is required)"},
        "reply_to": _EMAIL,
        "cc": dict(_ADDRESSES, description="beta, lot A"),
        "bcc": dict(_ADDRESSES, description="beta, lot A"),
        "tags": {"type": "object", "additionalProperties": {"type": "string"}, "description": "Up to 10 name -> value tags"},
        "confirmation_token": {"type": "string", "description": "Token returned by the preview call. Pass it ONLY after "
                               "the user explicitly approved this exact email."},
    },
}


def _tool(name: str, title: str, description: str, schema: Dict[str, Any], *, read_only: bool) -> Dict[str, Any]:
    return {"name": name, "title": title, "description": description, "inputSchema": schema,
            "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": not read_only,
                            "idempotentHint": read_only, "openWorldHint": not read_only}}


def _obj(required: List[str], **props: Any) -> Dict[str, Any]:
    return {"type": "object", "additionalProperties": False, "required": required, "properties": props}


# name -> (tool definition, handler(galon, args)). Reading tools only ever issue GET requests.
READ_TOOLS: Dict[str, Any] = {
    "get_email": (_tool("get_email", "Read an email", "Status and details of one email (beta, lot B). "
                        "Until lot B is served use get_job with the id returned by send_email.",
                        _obj(["id"], id=_ID), read_only=True), lambda g, a: g.emails.get(a["id"])),
    "list_emails": (_tool("list_emails", "List emails", "Recently sent emails (beta, lot B).",
                          _obj([], limit={"type": "integer", "minimum": 1, "maximum": 100}), read_only=True),
                    lambda g, a: g.emails.list({"limit": a.get("limit")})),
    "get_job": (_tool("get_job", "Read a job", "State of the asynchronous job behind a send "
                      "(status: queued, running, succeeded, failed, cancelled, uncertain).",
                      _obj(["id"], id=_ID), read_only=True), lambda g, a: g.jobs.get(a["id"])),
    "list_domains": (_tool("list_domains", "List domains", "Sending domains and their DNS status (beta, lot D).",
                           _obj([]), read_only=True), lambda g, a: g.domains.list()),
    "get_domain": (_tool("get_domain", "Read a domain", "One sending domain and its DNS records (beta, lot D).",
                         _obj(["id"], id=_ID), read_only=True), lambda g, a: g.domains.get(a["id"])),
    "list_api_keys": (_tool("list_api_keys", "List API keys", "Key metadata of the project (never the secrets).",
                            _obj([]), read_only=True), lambda g, a: g.api_keys.list()),
    "list_webhooks": (_tool("list_webhooks", "List webhooks", "Webhook endpoints of the project (never the secrets).",
                            _obj([]), read_only=True), lambda g, a: g.webhooks.list()),
    "list_webhook_deliveries": (_tool("list_webhook_deliveries", "List webhook deliveries",
                                      "Recent webhook deliveries and their status.", _obj([]), read_only=True),
                                lambda g, a: g.webhooks.deliveries()),
}

SEND_TOOL = _tool(
    "send_email", "Send an email",
    "Sends ONE transactional email through Galon Mail. Never call it to look something up. "
    "The first call does NOT send: it returns a preview and a confirmation_token. Show the preview "
    "to the user, and call again with the same fields plus confirmation_token only after the user "
    "explicitly says yes. Changing any field requires a new preview.",
    SEND_SCHEMA, read_only=False)


def _canonical(email: Mapping[str, Any]) -> bytes:
    return json.dumps({k: v for k, v in email.items() if k != "confirmation_token"},
                      sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class Server:
    def __init__(self, *, env: Optional[Mapping[str, str]] = None,
                 client_factory: Optional[Callable[..., Galon]] = None,
                 stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout,
                 clock: Callable[[], float] = time.time) -> None:
        self.env = os.environ if env is None else env
        self.client_factory = client_factory or Galon
        self.stdin, self.stdout, self.clock = stdin, stdout, clock
        self.read_only = (self.env.get("GALON_MCP_READ_ONLY") or "").strip() == "1"
        self.client_can_elicit = False
        self._galon: Optional[Galon] = None
        self._pending: Deque[Dict[str, Any]] = deque()
        self._tokens: Dict[str, Dict[str, Any]] = {}
        self._token_key = secrets.token_bytes(32)
        self._next_id = 0

    # ---- transport -------------------------------------------------------------------------
    def _write(self, message: Dict[str, Any]) -> None:
        self.stdout.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.stdout.flush()

    def _read(self) -> Optional[Dict[str, Any]]:
        if self._pending:
            return self._pending.popleft()
        while True:
            line = self.stdin.readline()
            if not line:
                return None
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except ValueError:
                self._write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                continue
            if isinstance(message, dict):
                return message

    def _ask_client(self, method: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Sends a request to the client and waits for its answer; other messages are queued."""
        self._next_id += 1
        rid = "galon-%d" % self._next_id
        self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        held: List[Dict[str, Any]] = []
        try:
            while True:
                message = self.stdin.readline()
                if not message:
                    return None
                try:
                    parsed = json.loads(message)
                except ValueError:
                    continue
                if isinstance(parsed, dict) and parsed.get("id") == rid and "method" not in parsed:
                    return parsed
                if isinstance(parsed, dict):
                    held.append(parsed)
        finally:
            self._pending.extend(held)

    # ---- galon -----------------------------------------------------------------------------
    def galon(self) -> Galon:
        if self._galon is None:
            key = (self.env.get("GALON_API_KEY") or "").strip()
            if not key:
                raise GalonError("GALON_API_KEY is not set in this MCP server's environment.", code="api_key_missing")
            options: Dict[str, Any] = {}
            if self.env.get("GALON_BASE_URL"):
                options["base_url"] = self.env["GALON_BASE_URL"]
            if self.env.get("GALON_PROJECT_ID"):
                options["project_id"] = self.env["GALON_PROJECT_ID"]
            self._galon = self.client_factory(key, **options)
        return self._galon

    def tools(self) -> List[Dict[str, Any]]:
        tools = [definition for definition, _ in READ_TOOLS.values()]
        return tools if self.read_only else [SEND_TOOL] + tools

    # ---- confirmation ----------------------------------------------------------------------
    def _token_for(self, email: Mapping[str, Any]) -> str:
        nonce = secrets.token_hex(8)
        digest = hmac.new(self._token_key, nonce.encode() + _canonical(email), hashlib.sha256).hexdigest()[:32]
        token = "cfm_%s_%s" % (nonce, digest)
        self._tokens[token] = {"digest": hashlib.sha256(_canonical(email)).hexdigest(),
                               "expires": self.clock() + TOKEN_TTL_SECONDS, "used": False}
        return token

    @staticmethod
    def _preview(email: Mapping[str, Any]) -> Dict[str, Any]:
        body = email.get("text") or email.get("html") or ""
        return {k: email[k] for k in ("from", "to", "cc", "bcc", "reply_to", "subject", "tags") if k in email} | {
            "body_preview": body[:400] + ("…" if len(body) > 400 else "")}

    def _send(self, args: Dict[str, Any]) -> Dict[str, Any]:
        email = {k: v for k, v in args.items() if k != "confirmation_token"}
        if not (email.get("text") or email.get("html")):
            return self._error_result("text or html is required")
        if self.client_can_elicit:
            preview = self._preview(email)
            answer = self._ask_client("elicitation/create", {
                "message": "Send this email with Galon Mail?\n" + json.dumps(preview, indent=2, ensure_ascii=False),
                "requestedSchema": {"type": "object", "required": ["confirm"], "properties": {
                    "confirm": {"type": "boolean", "title": "Send this email", "description": "Tick to send it now"}}}})
            result = (answer or {}).get("result") or {}
            if result.get("action") != "accept" or (result.get("content") or {}).get("confirm") is not True:
                return self._text_result({"sent": False, "reason": "The user did not confirm. Nothing was sent."})
            key = "mcp-" + hashlib.sha256(_canonical(email)).hexdigest()[:40] + "-" + secrets.token_hex(4)
            return self._deliver(email, key)

        token = args.get("confirmation_token")
        if not token:
            return self._text_result({
                "sent": False, "preview": self._preview(email), "confirmation_token": self._token_for(email),
                "next_step": "Show this preview to the user. Call send_email again with the same fields and this "
                             "confirmation_token only if the user explicitly confirms. It expires in 10 minutes."})
        entry = self._tokens.get(str(token))
        if entry is None or entry["expires"] < self.clock():
            return self._error_result("Unknown or expired confirmation_token. Ask for a new preview. Nothing was sent.")
        if entry["used"]:
            return self._error_result("This confirmation_token was already used. Nothing was sent again.")
        if not hmac.compare_digest(entry["digest"], hashlib.sha256(_canonical(email)).hexdigest()):
            return self._error_result("The email differs from the confirmed preview. Ask for a new preview. Nothing was sent.")
        entry["used"] = True
        # Same token -> same Idempotency-Key: a transport retry can never send twice.
        return self._deliver(email, "mcp-" + hashlib.sha256(str(token).encode()).hexdigest()[:48])

    def _deliver(self, email: Dict[str, Any], idempotency_key: str) -> Dict[str, Any]:
        result = self.galon().emails.send(email, idempotency_key=idempotency_key)
        return self._text_result({"sent": True, "result": result})

    # ---- results ---------------------------------------------------------------------------
    @staticmethod
    def _text_result(payload: Any) -> Dict[str, Any]:
        out = {"content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}], "isError": False}
        if isinstance(payload, dict):
            out["structuredContent"] = payload
        return out

    @staticmethod
    def _error_result(message: str) -> Dict[str, Any]:
        return {"content": [{"type": "text", "text": message}], "isError": True}

    def call_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if name == "send_email" and not self.read_only:
                return self._send(args)
            if name in READ_TOOLS:
                return self._text_result(READ_TOOLS[name][1](self.galon(), args))
        except GalonError as e:
            return self._error_result("Galon error %s (%s): %s" % (e.status if e.status is not None else "-", e.code, e.message))
        except (KeyError, TypeError, ValueError) as e:
            return self._error_result("Invalid arguments: %s" % e)
        return self._error_result("Unknown tool: %s" % name)

    # ---- dispatch --------------------------------------------------------------------------
    def handle(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method, mid, params = message.get("method"), message.get("id"), message.get("params") or {}
        if method is None:
            return None  # a stray response
        if mid is None:
            return None  # notifications (initialized, cancelled, ...)
        if method == "initialize":
            asked = params.get("protocolVersion")
            self.client_can_elicit = "elicitation" in (params.get("capabilities") or {})
            result = {"protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                      "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "galon-mail", "title": "Galon Mail", "version": VERSION},
                      "instructions": "Galon Mail tools. Reading tools never send. send_email needs the user's "
                                      "explicit confirmation of the exact email before anything leaves."}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self.tools()}
        elif method == "tools/call":
            result = self.call_tool(str(params.get("name")), dict(params.get("arguments") or {}))
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found: %s" % method}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def serve(self) -> None:
        while True:
            message = self._read()
            if message is None:
                return
            reply = self.handle(message)
            if reply is not None:
                self._write(reply)


def main() -> int:  # pragma: no cover
    Server().serve()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
