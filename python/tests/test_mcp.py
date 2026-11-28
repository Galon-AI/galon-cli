import io
import json
import unittest

from _fake import FakeServer

from galon import Galon
from galon.mcp_server import READ_TOOLS, Server

EMAIL = {"from": "a@x.test", "to": "b@y.test", "subject": "Facture", "text": "Bonjour"}


class Wire:
    """Drives the server over in-memory stdio, the way an MCP client would."""

    def __init__(self, lines, env=None, server=None, clock=None):
        self.http = server or FakeServer((202, {"email": {"id": "j1"}, "replayed": False}))
        self.stdin = io.StringIO("".join(json.dumps(l) + "\n" for l in lines))
        self.stdout = io.StringIO()
        made = []

        def factory(key, **options):
            made.append(key)
            return Galon(key, base_url="https://api.test/v1", project_id="p_1",
                         transport=self.http.transport, sleep=self.http.sleep)
        self.made = made
        kw = {"clock": clock} if clock else {}
        self.server = Server(env={"GALON_API_KEY": "gln_test_mcp_key", **(env or {})}, client_factory=factory,
                             stdin=self.stdin, stdout=self.stdout, **kw)

    def run(self):
        self.server.serve()
        return [json.loads(l) for l in self.stdout.getvalue().splitlines()]


def init(caps=None, version="2025-06-18"):
    return {"jsonrpc": "2.0", "id": 0, "method": "initialize",
            "params": {"protocolVersion": version, "capabilities": caps or {}, "clientInfo": {"name": "t", "version": "1"}}}


def call(i, name, args):
    return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}


def payload(reply):
    return json.loads(reply["result"]["content"][0]["text"])


class Mcp(unittest.TestCase):
    def test_handshake_and_tool_annotations(self):
        out = Wire([init(), {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                    {"jsonrpc": "2.0", "id": 3, "method": "nope"}]).run()
        self.assertEqual(len(out), 4, "notifications get no reply")
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "galon-mail")
        tools = {t["name"]: t for t in out[1]["result"]["tools"]}
        self.assertTrue({"send_email", "get_email", "list_domains", "get_job"} <= set(tools))
        self.assertTrue(tools["send_email"]["annotations"]["destructiveHint"])
        self.assertFalse(tools["send_email"]["annotations"]["readOnlyHint"])
        for name in READ_TOOLS:
            self.assertTrue(tools[name]["annotations"]["readOnlyHint"], name)
        for t in tools.values():
            self.assertNotIn("api_key", json.dumps(t["inputSchema"]).lower(), "no tool takes a key")
        self.assertEqual(out[2]["result"], {})
        self.assertEqual(out[3]["error"]["code"], -32601)

    def test_reading_tools_never_send(self):
        lines = [init()]
        for i, name in enumerate(READ_TOOLS, start=1):
            lines.append(call(i, name, {"id": "x1"} if "id" in READ_TOOLS[name][0]["inputSchema"]["required"] else {}))
        w = Wire(lines, server=FakeServer((200, {"data": []})))
        out = w.run()
        self.assertEqual(len(out), len(READ_TOOLS) + 1)
        self.assertTrue(all(not r["result"]["isError"] for r in out[1:]), out)
        self.assertEqual({s["method"] for s in w.http.seen}, {"GET"})
        self.assertFalse(any(s["url"].endswith("/emails") and s["method"] == "POST" for s in w.http.seen))

    def test_send_needs_a_preview_then_the_token_for_the_same_email(self):
        first = Wire([init(), call(1, "send_email", EMAIL)])
        out = first.run()
        preview = payload(out[1])
        self.assertFalse(preview["sent"])
        self.assertEqual(first.http.seen, [], "the preview sends nothing")
        token = preview["confirmation_token"]
        self.assertEqual(preview["preview"]["subject"], "Facture")

        # Same server instance: confirm, then try to reuse and to alter.
        w = first
        w.stdin = io.StringIO("".join(json.dumps(l) + "\n" for l in [
            call(2, "send_email", dict(EMAIL, subject="Autre", confirmation_token=token)),
            call(3, "send_email", dict(EMAIL, confirmation_token="cfm_forged_0000")),
            call(4, "send_email", dict(EMAIL, confirmation_token=token)),
            call(5, "send_email", dict(EMAIL, confirmation_token=token)),
        ]))
        w.server.stdin, w.stdout = w.stdin, io.StringIO()
        w.server.stdout = w.stdout
        out = w.run()
        self.assertTrue(out[0]["result"]["isError"], "an altered email is refused")
        self.assertTrue(out[1]["result"]["isError"], "a forged token is refused")
        self.assertTrue(payload(out[2])["sent"])
        self.assertTrue(out[3]["result"]["isError"], "a token is single-use")
        posts = [s for s in w.http.seen if s["method"] == "POST"]
        self.assertEqual(len(posts), 1, "exactly one email left")
        self.assertEqual(posts[0]["body"]["to_email"], "b@y.test")
        self.assertTrue(posts[0]["headers"]["Idempotency-Key"].startswith("mcp-"))
        self.assertEqual(w.made, ["gln_test_mcp_key"])
        self.assertNotIn("gln_test_mcp_key", w.stdout.getvalue())

    def test_token_expires(self):
        now = [1000.0]
        w = Wire([init(), call(1, "send_email", EMAIL)], clock=lambda: now[0])
        token = payload(w.run()[1])["confirmation_token"]
        now[0] += 601
        w.server.stdin = io.StringIO(json.dumps(call(2, "send_email", dict(EMAIL, confirmation_token=token))) + "\n")
        w.server.stdout = w.stdout = io.StringIO()
        self.assertTrue(w.run()[0]["result"]["isError"])
        self.assertEqual(w.http.seen, [])

    def test_elicitation_asks_the_human(self):
        for answer, sent in (({"action": "decline"}, False), ({"action": "accept", "content": {"confirm": False}}, False),
                             ({"action": "accept", "content": {"confirm": True}}, True)):
            lines = [init({"elicitation": {}}), call(1, "send_email", EMAIL),
                     {"jsonrpc": "2.0", "id": "galon-1", "result": answer}]
            w = Wire(lines)
            out = w.run()
            self.assertEqual(out[1]["method"], "elicitation/create")
            self.assertIn("Facture", out[1]["params"]["message"])
            self.assertEqual(payload(out[2])["sent"], sent, answer)
            self.assertEqual(len([s for s in w.http.seen if s["method"] == "POST"]), 1 if sent else 0, answer)

    def test_read_only_mode_and_missing_key(self):
        out = Wire([init(), {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, call(2, "send_email", EMAIL)],
                   env={"GALON_MCP_READ_ONLY": "1"}).run()
        self.assertNotIn("send_email", {t["name"] for t in out[1]["result"]["tools"]})
        self.assertTrue(out[2]["result"]["isError"])
        w = Wire([init(), call(1, "list_domains", {})])
        w.server.env = {}
        out = w.run()
        self.assertTrue(out[1]["result"]["isError"])
        self.assertIn("GALON_API_KEY", out[1]["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
