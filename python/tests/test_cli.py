import io
import json
import os
import tempfile
import unittest

from _fake import FakeServer, spec

from galon import Galon
from galon.cli import main


def run(argv, env=None, server=None, stdin=""):
    server = server or FakeServer((200, {"ok": True}))
    out, err = io.StringIO(), io.StringIO()
    made = []

    def factory(key, **options):
        made.append((key, options))
        options.setdefault("base_url", "https://api.test/v1")
        return Galon(key, transport=server.transport, sleep=server.sleep, **options)

    env = {"GALON_API_KEY": "gln_test_env_key", **(env or {})}
    code = main(argv, env=env, client_factory=factory, stdout=out, stderr=err, stdin=io.StringIO(stdin))
    return code, out.getvalue(), err.getvalue(), server, made


class Cli(unittest.TestCase):
    def test_login_project_and_capabilities_use_key_bound_catalog(self):
        catalog = {"project_id": "p_key", "environment": "test", "tools": [{"id": "build"}]}
        code, out, err, s, _ = run(["login"], server=FakeServer((200, catalog)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), {"authenticated": True, "project_id": "p_key",
                                           "environment": "test", "capability_count": 1})
        self.assertNotIn("gln_test_env_key", out + err)
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/tools")

        code, out, err, s, _ = run(["project", "current"], server=FakeServer((200, catalog)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), {"project_id": "p_key", "environment": "test"})
        self.assertEqual(s.seen[0]["method"], "GET")

        code, out, err, s, _ = run(["capabilities"], server=FakeServer((200, catalog)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), catalog)
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/tools")

    def test_build_create_get_cancel_and_artifacts(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"runtime": "node", "command": "npm run build"}, f)
        try:
            s = FakeServer((202, {"build": {"id": "b1"}, "replayed": False}))
            code, out, err, s, _ = run(
                ["builds", "create", "--plan-file", f.name, "--idempotency-key", "commit-abc"], server=s)
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["build"]["id"], "b1")
            self.assertEqual(s.seen[0]["method"], "POST")
            self.assertEqual(s.seen[0]["url"], "https://api.test/v1/builds")
            self.assertEqual(s.seen[0]["headers"]["Idempotency-Key"], "commit-abc")
            self.assertEqual(s.seen[0]["body"], {"plan": {"runtime": "node", "command": "npm run build"}})
        finally:
            os.unlink(f.name)

        cases = [
            (["builds", "get", "b1"], "GET", "/builds/b1"),
            (["builds", "cancel", "b1"], "POST", "/builds/b1/cancel"),
            (["builds", "artifacts", "b1"], "GET", "/builds/b1/artifacts"),
        ]
        for argv, method, suffix in cases:
            code, _, err, s, _ = run(argv)
            self.assertEqual(code, 0, (argv, err))
            self.assertEqual((s.seen[0]["method"], s.seen[0]["url"]),
                             (method, "https://api.test/v1" + suffix))

    def test_build_plan_must_be_small_json_object(self):
        for raw, message in (("[]", "JSON object"), ("{", "valid JSON"),
                             ("x" * (128 * 1024 + 1), "128 KiB")):
            code, out, err, s, made = run(
                ["builds", "create", "--plan-file", "-", "--idempotency-key", "safe"], stdin=raw)
            self.assertEqual(code, 2)
            self.assertIn(message, err)
            self.assertEqual(s.seen, [])
            self.assertEqual(len(made), 1)  # client constructed, but no HTTP call is made

    def test_unpublished_capabilities_are_explicit_and_offline(self):
        for capability in ("secrets",):
            out, err = io.StringIO(), io.StringIO()
            made = []

            def factory(*args, **kwargs):
                made.append((args, kwargs))
                raise AssertionError("offline status must not create a client")

            code = main([capability, "status"], env={}, client_factory=factory, stdout=out, stderr=err)
            self.assertEqual(code, 3, capability)
            self.assertEqual(err.getvalue(), "")
            status = json.loads(out.getvalue())
            self.assertEqual(status["capability"], capability)
            self.assertFalse(status["available"])
            self.assertEqual(status["code"], "capability_not_published")
            self.assertEqual(made, [])

    def test_deploy_commands_call_the_published_key_routes(self):
        # D-04CI lot 8 : deploy et logs ne sont plus « non publiés » ; chaque commande appelle sa route du contrat.
        for argv, method, suffix in (
                (["deploy", "list", "--limit", "5"], "GET", "/deploy/journeys?limit=5"),
                (["deploy", "get", "djy_1"], "GET", "/deploy/journeys/djy_1"),
                (["deploy", "logs", "djy_1", "--after", "7"], "GET", "/deploy/journeys/djy_1/build-logs?after=7"),
                (["deploy", "env"], "GET", "/deploy/env"),
                (["deploy", "status"], "GET", "/deploy/production/status"),
                (["deploy", "promote", "djy_1", "--yes"], "POST", "/deploy/production/promote"),
                (["deploy", "rollback", "--yes"], "POST", "/deploy/production/rollback"),
                (["logs", "rti_1", "--lines", "50"], "GET", "/deploy/runtime/rti_1/logs?lines=50")):
            code, _, err, s, _ = run(argv)
            self.assertEqual(code, 0, (argv, err))
            self.assertEqual((s.seen[0]["method"], s.seen[0]["url"]), (method, "https://api.test/v1" + suffix))

    def test_deploy_production_changes_need_yes_and_bounds_are_checked(self):
        for argv, message in ((["deploy", "promote", "djy_1"], "--yes"), (["deploy", "rollback"], "--yes"),
                              (["deploy", "list", "--limit", "101"], "--limit"),
                              (["logs", "rti_1", "--lines", "0"], "--lines")):
            code, _, err, s, _ = run(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(message, err)
            self.assertEqual(s.seen, [])

    def test_costs_status_reads_the_key_bound_projection(self):
        projection = {"schema": "galon.api.project-costs.v1", "project_id": "p_key",
                      "spend_usd_cents": 391,
                      "coverage": {"subscriptions": "measured", "usage_based": "not_measured"}}
        code, out, err, server, _ = run(["costs", "status"], server=FakeServer((200, projection)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual((server.seen[0]["method"], server.seen[0]["url"]),
                         ("GET", "https://api.test/v1/costs"))

    def test_usage_status_reads_recorded_quantities_not_an_invoice(self):
        projection = {"schema": "galon.api.project-metering.v1", "project_id": "p_key",
                      "status": "recorded", "billing_status": "not_invoice",
                      "lines": [{"service": "storage", "unit": "byte_hour", "quantity": "12"}]}
        code, out, err, server, _ = run(["usage", "status"], server=FakeServer((200, projection)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual((server.seen[0]["method"], server.seen[0]["url"]),
                         ("GET", "https://api.test/v1/metering"))

    def test_limits_status_never_treats_missing_policy_as_unlimited(self):
        projection = {"schema": "galon.api.project-limits.v1", "project_id": "p_key",
                      "status": "not_configured", "services": [],
                      "coverage": {"customer_limits": "not_configured",
                                   "provider_limits": "not_exposed",
                                   "preflight_decision": "required_before_execution"}}
        code, out, err, server, _ = run(["limits", "status"], server=FakeServer((200, projection)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual((server.seen[0]["method"], server.seen[0]["url"]),
                         ("GET", "https://api.test/v1/limits"))

    def test_estimates_create_reads_a_bounded_json_request(self):
        request = {"besoin": "Stocker mes fichiers", "usage": {"storage": {
            "stored_bytes": 100, "write": 1, "read": 1, "egress_bytes": 1}}}
        projection = {"schema": "galon.api.project-estimate.v1", "project_id": "p_key",
                      "estimate": {"status": "incomplete", "effects_allowed": False}}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as stream:
            json.dump(request, stream)
            path = stream.name
        try:
            code, out, err, server, _ = run(
                ["estimates", "create", "--request-file", path],
                server=FakeServer((200, projection)))
        finally:
            os.unlink(path)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual((server.seen[0]["method"], server.seen[0]["url"],
                          server.seen[0]["body"]),
                         ("POST", "https://api.test/v1/estimates", request))

    def test_estimates_create_refuses_more_than_16_kib_before_http(self):
        code, _out, err, server, _ = run(
            ["estimates", "create", "--request-file", "-"],
            stdin=json.dumps({"besoin": "x" * (16 * 1024)}))
        self.assertEqual(code, 2)
        self.assertIn("estimate request exceeds 16 KiB", err)
        self.assertEqual(server.seen, [])

    def test_preparations_create_posts_a_sealed_estimate_with_idempotency(self):
        estimate = {"schema": "galon.api.project-estimate.v1", "project_id": "p_key",
                    "environment": "test", "estimate": {"fingerprint": "e" * 64},
                    "fingerprint": "f" * 64}
        projection = {"schema": "galon.api.project-preparation.v1",
                      "preparation_id": "prep-1", "effects_allowed": False,
                      "executable": False, "replayed": False}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as stream:
            json.dump(estimate, stream)
            path = stream.name
        try:
            code, out, err, server, _ = run([
                "preparations", "create", "--estimate-file", path,
                "--idempotency-key", "prepare-demo-001",
            ], server=FakeServer((201, projection)))
        finally:
            os.unlink(path)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual(server.seen[0]["body"], {"estimate": estimate})
        self.assertEqual(server.seen[0]["headers"]["Idempotency-Key"], "prepare-demo-001")

    def test_preparations_get_reads_by_id_without_a_body(self):
        projection = {"schema": "galon.api.project-preparation.v1",
                      "preparation_id": "20000000-0000-4000-8000-000000000001",
                      "effects_allowed": False, "executable": False,
                      "replayed": False}
        code, out, err, server, _ = run([
            "preparations", "get", projection["preparation_id"],
        ], server=FakeServer((200, projection)))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), projection)
        self.assertEqual(server.seen[0]["method"], "GET")
        self.assertTrue(server.seen[0]["url"].endswith(
            "/preparations/" + projection["preparation_id"]))
        self.assertIsNone(server.seen[0]["body"])

    def test_emails_send(self):
        s = FakeServer((202, {"email": {"id": "j1"}, "replayed": False}))
        code, out, err, s, made = run(["emails", "send", "--from", "a@x.test", "--to", "b@y.test", "--subject", "Hi",
                                       "--text", "Hello", "--tag", "kind=welcome", "--idempotency-key", "signup-42"], server=s)
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["email"]["id"], "j1")
        self.assertEqual(made[0][0], "gln_test_env_key")
        self.assertEqual(s.seen[0]["method"], "POST")
        self.assertTrue(s.seen[0]["url"].endswith("/emails"))
        self.assertEqual(s.seen[0]["headers"]["Idempotency-Key"], "signup-42")
        self.assertEqual(s.seen[0]["body"], {"from_email": "a@x.test", "to_email": "b@y.test", "subject": "Hi",
                                             "text": "Hello", "tags": {"kind": "welcome"}})

    def test_html_from_file_and_stdin(self):
        with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
            f.write("<p>é</p>")
        try:
            code, _, err, s, _ = run(["emails", "send", "--from", "a@x.test", "--to", "b@y.test", "--subject", "S",
                                      "--html-file", f.name])
            self.assertEqual(code, 0, err)
            self.assertEqual(s.seen[0]["body"]["html"], "<p>é</p>")
        finally:
            os.unlink(f.name)
        code, _, _, s, _ = run(["emails", "send", "--from", "a@x.test", "--to", "b@y.test", "--subject", "S",
                                "--text-file", "-"], stdin="from stdin")
        self.assertEqual(s.seen[0]["body"]["text"], "from stdin")

    def test_domains_list_and_keys_create(self):
        code, _, _, s, _ = run(["domains", "list"])
        self.assertEqual((code, s.seen[0]["method"], s.seen[0]["url"]), (0, "GET", "https://api.test/v1/domains"))
        code, _, _, s, _ = run(["--project", "p_7", "keys", "create", "--scope", "mail:send", "--environment", "test"])
        self.assertEqual(code, 0)
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/projects/p_7/keys")
        self.assertEqual(s.seen[0]["body"], {"scopes": ["mail:send"], "environment": "test"})
        code, _, _, s, _ = run(["keys", "list"], env={"GALON_PROJECT_ID": "p_env"})
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/projects/p_env/keys")

    def test_key_is_never_taken_from_argv(self):
        for argv in (["--api-key", "x", "domains", "list"], ["--api-key=x", "domains", "list"],
                     ["domains", "list", "gln_live_abcdef"], ["--key", "x", "domains", "list"]):
            code, out, err, s, made = run(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("GALON_API_KEY", err)
            self.assertEqual((s.seen, made), ([], []), argv)

    def test_missing_key_and_api_error(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["domains", "list"], env={}, stdout=out, stderr=err), 2)
        self.assertIn("GALON_API_KEY", err.getvalue())
        s = FakeServer((403, {"detail": {"code": "scope_missing", "message": "Le scope mail:send est requis."}}))
        code, out, err, _, _ = run(["emails", "send", "--from", "a@x.test", "--to", "b@y.test", "--subject", "S",
                                    "--text", "t"], server=s)
        self.assertEqual(code, 1)
        self.assertIn("scope_missing", err)
        self.assertNotIn("gln_test_env_key", out + err)
        code, _, err, _, _ = run(["emails", "send", "--from", "a@x.test", "--to", "b@y.test", "--subject", "S"])
        self.assertEqual(code, 2)
        self.assertIn("--text", err)

    def test_webhook_verify_offline(self):
        v = spec("webhook_vectors.json")
        first = v["cases"][0]
        out, err = io.StringIO(), io.StringIO()
        import galon.webhooks as W
        real = W.time.time
        W.time.time = lambda: first["now"]
        try:
            code = main(["webhooks", "verify", "--file", "-", "--signature", first["header"]],
                        env={"GALON_WEBHOOK_SECRET": v["secret"]}, stdout=out, stderr=err, stdin=io.StringIO(first["body"]))
        finally:
            W.time.time = real
        self.assertEqual(code, 0, err.getvalue())
        self.assertEqual(json.loads(out.getvalue())["id"], "e" * 64)
        tampered = v["cases"][4]
        out, err = io.StringIO(), io.StringIO()
        code = main(["webhooks", "verify", "--file", "-", "--signature", tampered["header"]],
                    env={"GALON_WEBHOOK_SECRET": v["secret"]}, stdout=out, stderr=err, stdin=io.StringIO(tampered["body"]))
        self.assertEqual(code, 1)




class UpgradeChannels(unittest.TestCase):
    """`galon upgrade` names the one channel that installed this copy (more in test_upgrade_upload.py)."""

    def setUp(self):
        import importlib.util
        path = os.path.join(os.path.dirname(__file__), "..", "src", "galon", "galon_commandes.py")
        spec_ = importlib.util.spec_from_file_location("galon_commandes_upgrade_test", path)
        self.m = importlib.util.module_from_spec(spec_)
        spec_.loader.exec_module(self.m)

    def test_npm_binary(self):
        for exe in ("/usr/lib/node_modules/@galon-ai/cli-linux-x64/bin/galon",
                    "C:\\Users\\a\\AppData\\Roaming\\npm\\node_modules\\@galon-ai\\cli-win32-x64\\bin\\galon.exe"):
            self.assertEqual(self.m.upgrade_channels(exe, True), ["npm install -g @galon-ai/cli"])

    def test_other_installs(self):
        pip = ["pip install --upgrade galon"]
        self.assertEqual(self.m.upgrade_channels("/usr/bin/python3", False), pip)
        self.assertEqual(self.m.upgrade_channels("/x/node_modules/@galon-ai/cli-linux-x64/bin/galon", False), pip)
        self.assertEqual(self.m.upgrade_channels("/opt/homebrew/Cellar/galon/1.0.3/bin/galon", True),
                         ["brew upgrade galon-ai/tap/galon"])
        self.assertEqual(self.m.upgrade_channels("/usr/local/bin/galon", True),
                         ["download it from https://github.com/Galon-AI/galon-cli/releases/latest"])


if __name__ == "__main__":
    unittest.main()
