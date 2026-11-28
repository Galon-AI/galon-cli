import json
import os
import re
import unittest
from unittest import mock

from _fake import FakeServer, spec

import galon
from galon import (BETA, Galon, GalonAuthenticationError, GalonConflictError, GalonConnectionError, GalonError,
                   GalonNotFoundError, GalonPermissionError, GalonRateLimitError, GalonServerError,
                   GalonValidationError, GalonWebhookVerificationError, backoff, parse_retry_after,
                   serialize_email, verify_webhook)
from galon.resources import RESOURCES


def snake(name):
    return re.sub(r"[A-Z]", lambda m: "_" + m.group(0).lower(), name)


class Routes(unittest.TestCase):
    def test_every_spec_route_is_a_method_with_same_verb_path_and_beta_lot(self):
        routes = spec("routes.json")["routes"]
        declared = set()
        for r in routes:
            resource, method = snake(r["resource"]), snake(r["method"])
            server = FakeServer((200, {}))
            target = getattr(server.client(), resource)
            fn = getattr(target, method, None)
            self.assertTrue(callable(fn), "%s.%s is missing" % (resource, method))
            args = []
            if "{id}" in r["path"]:
                args.append("id_1")
            if r["body"]:
                args.append([] if resource == "batch" else {"scopes": ["mail:send"]} if resource == "api_keys" else {})
            fn(*args)
            path = r["path"].replace("{id}", "id_1").replace("{project_id}", "p_1")
            self.assertEqual(server.seen[0]["method"], r["http"], "%s.%s" % (resource, method))
            self.assertEqual(server.seen[0]["url"], "https://api.test/v1" + path, "%s.%s" % (resource, method))
            self.assertEqual(BETA.get(resource + "." + method), r["beta"], "beta lot of %s.%s" % (resource, method))
            declared.add(resource + "." + method)
        self.assertEqual(set(BETA) - declared, set(), "BETA lists methods absent from routes.json")
        for name, cls in RESOURCES.items():
            public = {m for m in dir(cls) if not m.startswith("_") and callable(getattr(cls, m))}
            public.discard("verify") if name == "webhooks" else None
            self.assertEqual({name + "." + m for m in public} - declared, set(), "methods outside routes.json")


class Sending(unittest.TestCase):
    def test_email_vectors(self):
        for case in spec("email_vectors.json")["cases"]:
            self.assertEqual(serialize_email(case["input"]), case["wire"], case["name"])
        self.assertEqual(serialize_email({"from": "a@x.test", "to": "b@y.test", "subject": "S", "text": "T",
                                          "replyTo": "r@x.test", "scheduledAt": "in 1 hour"}),
                         {"from_email": "a@x.test", "to_email": "b@y.test", "subject": "S", "text": "T",
                          "reply_to": "r@x.test", "scheduled_at": "in 1 hour"})

    def test_send_headers_and_body(self):
        s = FakeServer((202, {"email": {"id": "j1", "status": "queued"}, "replayed": False}))
        out = s.client().emails.send({"from": "a@x.test", "to": "b@y.test", "subject": "Ça va", "html": "<p>é</p>"})
        self.assertEqual(out["email"]["id"], "j1")
        h = s.seen[0]["headers"]
        self.assertEqual(h["Authorization"], "Bearer gln_test_fake")
        self.assertEqual(h["Content-Type"], "application/json")
        self.assertEqual(h["Idempotency-Key"], "idem-1")
        self.assertTrue(h["User-Agent"].startswith("galon-python/"))
        self.assertEqual(s.seen[0]["body"], {"from_email": "a@x.test", "to_email": "b@y.test", "subject": "Ça va", "html": "<p>é</p>"})

    def test_batch_keeps_array_signature_and_wraps_exact_serialized_wire_body(self):
        s = FakeServer((202, {
            "schema": "galon.api.batch-submission.v1", "object": "job_submission_batch",
            "data": [], "atomic": True, "replayed": False, "idempotency": {
                "status": "created", "same_key_required_for_retry": True, "key_returned": False,
            }, "emails": [{"id": "j1", "scheduled_at": "2026-11-02T08:00:00Z"}],
        }))
        result = s.client().batch.send([
            {"from": "a@x.test", "to": "b@y.test", "subject": "Premier", "text": "Un",
             "replyTo": "reply@x.test"},
            {"from_email": "c@x.test", "to": ["d@y.test", "e@y.test"], "subject": "Second",
             "html": "<p>Deux</p>", "scheduled_at": "in 1 hour"},
        ], idempotency_key="batch-42")
        self.assertEqual(s.seen[0]["body"], {"emails": [
            {"from_email": "a@x.test", "to_email": "b@y.test", "subject": "Premier", "text": "Un",
             "reply_to": "reply@x.test"},
            {"from_email": "c@x.test", "to": ["d@y.test", "e@y.test"], "subject": "Second",
             "html": "<p>Deux</p>", "scheduled_at": "in 1 hour"},
        ]})
        self.assertEqual(s.seen[0]["headers"]["Idempotency-Key"], "batch-42")
        self.assertEqual(result["emails"][0]["scheduled_at"], "2026-11-02T08:00:00Z")

    def test_batch_refuses_fields_outside_closed_contract_without_issuing_a_request(self):
        cases = (
            ("attachments", [{"filename": "a.txt", "content": "YQ=="}]),
            ("headers", {"X-Custom-Id": "42"}),
            ("unexpected", "value"),
        )
        for field, value in cases:
            with self.subTest(field=field):
                s = FakeServer((202, {}))
                with self.assertRaisesRegex(
                        ValueError, r"^batch\.send does not support field: %s$" % field):
                    s.client().batch.send([
                        {"from": "a@x.test", "to": "b@y.test", "subject": "Valide", "text": "Un"},
                        {"from": "c@x.test", "to": "d@y.test", "subject": "Interdit", "text": "Deux",
                         field: value},
                    ])
                self.assertEqual(s.seen, [])

    def test_update_scheduled_email_typed_body_and_encoded_id(self):
        s = FakeServer((200, {"email": {"id": "j 1", "status": "queued"},
                              "scheduled_at": "2026-11-02T08:00:00Z"}))
        out = s.client().emails.update("j 1", {"scheduled_at": "2026-11-02T08:00:00Z"})
        self.assertEqual(out["scheduled_at"], "2026-11-02T08:00:00Z")
        self.assertEqual(s.seen[0]["method"], "PATCH")
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/emails/j%201")
        self.assertEqual(s.seen[0]["body"], {"scheduled_at": "2026-11-02T08:00:00Z"})

    def test_idempotency_key_is_reused_by_retries_and_absent_on_get(self):
        s = FakeServer((503, {}), (500, {}), (202, {"email": {"id": "j"}, "replayed": True}))
        s.client().emails.send({"from": "a@x.test", "to": "b@y.test", "subject": "S", "text": "t"},
                               idempotency_key="order-42-welcome")
        self.assertEqual([x["headers"]["Idempotency-Key"] for x in s.seen], ["order-42-welcome"] * 3)
        g = FakeServer((200, {"job": {}}))
        g.client().jobs.get("j1")
        self.assertNotIn("Idempotency-Key", g.seen[0]["headers"])

    def test_job_creation_and_domain_action_are_typed_high_level_resources(self):
        s = FakeServer(
            (202, {"job": {"id": "job-quote"}, "replayed": False}),
            (202, {"job": {"id": "job-renew"}, "replayed": False}),
            (202, {"job": {"id": "job-legacy"}, "replayed": False}),
        )
        client = s.client()
        quote = {"type": "domain.quote", "input": {
            "domain": "example.ci", "operation": "renew", "period": 1}}
        action = {"type": "domain.renew", "input": {
            "domain": "example.ci", "quote_id": "dqt_" + "a" * 64, "period": 1}}
        legacy = {"type": "domain.renew", "input": {
            "domain": "legacy.ci", "provider_price": {
                "amount_minor": 1200, "currency": "USD"}, "period": 1}}
        self.assertEqual(client.jobs.create(
            quote, idempotency_key="quote-example-ci")["job"]["id"], "job-quote")
        self.assertEqual(client.domain_actions.create(
            action, idempotency_key="renew-example-ci")["job"]["id"], "job-renew")
        self.assertEqual(client.domain_actions.create(
            legacy, idempotency_key="renew-legacy-ci")["job"]["id"], "job-legacy")
        self.assertEqual([(x["method"], x["url"], x["body"]) for x in s.seen], [
            ("POST", "https://api.test/v1/jobs", quote),
            ("POST", "https://api.test/v1/domain-actions", action),
            ("POST", "https://api.test/v1/domain-actions", legacy),
        ])
        self.assertEqual([x["headers"]["Idempotency-Key"] for x in s.seen],
                         ["quote-example-ci", "renew-example-ci", "renew-legacy-ci"])

    def test_query_encoding(self):
        s = FakeServer((200, {"data": []}))
        s.client().emails.list({"limit": 10, "after": "a b", "before": None})
        self.assertEqual(s.seen[0]["url"], "https://api.test/v1/emails?limit=10&after=a+b")

    def test_mail_journal_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(3)])
        emails = s.client().emails
        emails.get("a b")
        emails.list({"status": "delivered", "limit": 25})
        emails.metrics({"from": "2026-10-01", "to": "2026-10-31"})
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("GET", "https://api.test/v1/emails/a%20b"),
            ("GET", "https://api.test/v1/emails?status=delivered&limit=25"),
            ("GET", "https://api.test/v1/emails/metrics?from=2026-10-01&to=2026-10-31"),
        ])

    def test_domain_methods_paths_bodies_and_destructive_confirmation(self):
        s = FakeServer(*[(200, {}) for _ in range(6)])
        domains = s.client().domains
        domains.create({"name": "mail.example", "tls": "enforced", "open_tracking": False})
        domains.list()
        domains.get("d 1")
        domains.verify("d 1")
        domains.update("d 1", {"click_tracking": True})
        domains.remove("d 1", headers={"Galon-Confirm": "mail.example"})
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("POST", "https://api.test/v1/domains"), ("GET", "https://api.test/v1/domains"),
            ("GET", "https://api.test/v1/domains/d%201"),
            ("POST", "https://api.test/v1/domains/d%201/verify"),
            ("PATCH", "https://api.test/v1/domains/d%201"),
            ("DELETE", "https://api.test/v1/domains/d%201"),
        ])
        self.assertEqual(s.seen[0]["body"], {"name": "mail.example", "tls": "enforced",
                                              "open_tracking": False})
        self.assertEqual(s.seen[4]["body"], {"click_tracking": True})
        self.assertEqual(s.seen[5]["headers"]["Galon-Confirm"], "mail.example")

    def test_contacts_crud_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(5)])
        contacts = s.client().contacts
        contacts.create({"email": "awa@example.test", "first_name": "Awa", "properties": {"score": 3}})
        contacts.list({"limit": 25, "after": "c 0", "segment_id": "s 1"})
        contacts.get("awa+test@example.test")
        contacts.update("c 1", {"unsubscribed": True, "properties": {"score": None}})
        contacts.remove("c 1")
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("POST", "https://api.test/v1/contacts"),
            ("GET", "https://api.test/v1/contacts?limit=25&after=c+0&segment_id=s+1"),
            ("GET", "https://api.test/v1/contacts/awa%2Btest%40example.test"),
            ("PATCH", "https://api.test/v1/contacts/c%201"),
            ("DELETE", "https://api.test/v1/contacts/c%201"),
        ])
        self.assertEqual(s.seen[0]["body"], {"email": "awa@example.test", "first_name": "Awa",
                                               "properties": {"score": 3}})
        self.assertEqual(s.seen[3]["body"], {"unsubscribed": True, "properties": {"score": None}})

    def test_segments_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(4)])
        segments = s.client().segments
        segments.create({"name": "Clients actifs"})
        segments.list()
        segments.get("s 1")
        segments.remove("s 1")
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("POST", "https://api.test/v1/segments"), ("GET", "https://api.test/v1/segments"),
            ("GET", "https://api.test/v1/segments/s%201"), ("DELETE", "https://api.test/v1/segments/s%201"),
        ])
        self.assertEqual(s.seen[0]["body"], {"name": "Clients actifs"})

    def test_topics_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(5)])
        topics = s.client().topics
        topics.create({"name": "Nouveautés", "default_subscription": "opt_in", "visibility": "public"})
        topics.list()
        topics.get("t 1")
        topics.update("t 1", {"description": "Nouveaux produits", "visibility": "private"})
        topics.remove("t 1")
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("POST", "https://api.test/v1/topics"), ("GET", "https://api.test/v1/topics"),
            ("GET", "https://api.test/v1/topics/t%201"), ("PATCH", "https://api.test/v1/topics/t%201"),
            ("DELETE", "https://api.test/v1/topics/t%201"),
        ])
        self.assertEqual(s.seen[0]["body"], {"name": "Nouveautés", "default_subscription": "opt_in",
                                               "visibility": "public"})
        self.assertEqual(s.seen[3]["body"], {"description": "Nouveaux produits", "visibility": "private"})

    def test_templates_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(7)])
        templates = s.client().templates
        templates.create({"name": "Bienvenue", "alias": "welcome", "subject": "Bonjour {{{name}}}",
                          "html": "<p>Bonjour {{{name}}}</p>",
                          "variables": [{"key": "name", "type": "string"}]})
        templates.list({"limit": 10, "after": "t 0"})
        templates.get("welcome test")
        templates.update("t 1", {"text": "Bonjour {{{name}}}"})
        templates.publish("t 1")
        templates.duplicate("t 1")
        templates.remove("t 1")
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("POST", "https://api.test/v1/templates"),
            ("GET", "https://api.test/v1/templates?limit=10&after=t+0"),
            ("GET", "https://api.test/v1/templates/welcome%20test"),
            ("PATCH", "https://api.test/v1/templates/t%201"),
            ("POST", "https://api.test/v1/templates/t%201/publish"),
            ("POST", "https://api.test/v1/templates/t%201/duplicate"),
            ("DELETE", "https://api.test/v1/templates/t%201"),
        ])
        self.assertEqual(s.seen[0]["body"], {"name": "Bienvenue", "alias": "welcome",
                                               "subject": "Bonjour {{{name}}}",
                                               "html": "<p>Bonjour {{{name}}}</p>",
                                               "variables": [{"key": "name", "type": "string"}]})
        self.assertEqual(s.seen[3]["body"], {"text": "Bonjour {{{name}}}"})

    def test_webhook_update_and_secret_rotation_stable_routes(self):
        s = FakeServer(*[(200, {}) for _ in range(2)])
        webhooks = s.client().webhooks
        webhooks.update("w 1", {"active": False, "events": ["email.delivered"]}, project_id="p 1")
        webhooks.rotate_secret("w 1", project_id="p 1")
        self.assertEqual([(x["method"], x["url"]) for x in s.seen], [
            ("PATCH", "https://api.test/v1/projects/p%201/webhooks/w%201"),
            ("POST", "https://api.test/v1/projects/p%201/webhooks/w%201/rotate-secret"),
        ])
        self.assertEqual(s.seen[0]["body"], {"active": False, "events": ["email.delivered"]})


class Retries(unittest.TestCase):
    def test_429_retry_after_then_network_error_backoff(self):
        s = FakeServer((429, {}, {"Retry-After": "3"}), OSError("reset"), (200, {"job": {"id": "x"}}))
        self.assertEqual(s.client().jobs.get("x"), {"job": {"id": "x"}})
        self.assertEqual(len(s.seen), 3)
        self.assertEqual(s.sleeps[0], 3.0)
        self.assertTrue(0.5 <= s.sleeps[1] <= 1.0, s.sleeps)

    def test_gives_up_typed_after_max_retries_with_growing_delays(self):
        s = FakeServer((503, {"detail": {"code": "mail_unavailable", "message": "down"}}))
        with mock.patch("galon._http.random.random", return_value=1.0):
            with self.assertRaises(GalonServerError) as ctx:
                s.client(max_retries=3).jobs.get("x")
        self.assertEqual((ctx.exception.status, ctx.exception.code), (503, "mail_unavailable"))
        self.assertEqual(len(s.seen), 4)
        self.assertEqual(s.sleeps, [0.5, 1.0, 2.0])

    def test_connection_error_and_rate_limit_without_retry(self):
        s = FakeServer(OSError("refused"))
        with self.assertRaises(GalonConnectionError):
            s.client(max_retries=1).jobs.get("x")
        self.assertEqual(len(s.seen), 2)
        r = FakeServer((429, {}, {"retry-after": "7"}))
        with self.assertRaises(GalonRateLimitError) as ctx:
            r.client(max_retries=0).jobs.get("x")
        self.assertEqual(ctx.exception.retry_after, 7.0)

    def test_4xx_typed_and_never_retried(self):
        cases = [(400, "idempotency_key_invalid", GalonValidationError), (401, "api_key_invalid", GalonAuthenticationError),
                 (403, "scope_missing", GalonPermissionError), (404, "not_found", GalonNotFoundError),
                 (409, "idempotency_conflict", GalonConflictError), (422, "email_invalid", GalonValidationError)]
        for status, code, cls in cases:
            s = FakeServer((status, {"detail": {"code": code, "message": "m"}}))
            with self.assertRaises(cls) as ctx:
                s.client().emails.send({"from": "a@x.test", "to": "b@y.test", "subject": "S", "text": "t"})
            self.assertEqual((ctx.exception.status, ctx.exception.code), (status, code))
            self.assertEqual(len(s.seen), 1, "no retry on %d" % status)
        self.assertTrue(ctx.exception.is_idempotency_conflict if isinstance(ctx.exception, GalonConflictError) else True)
        s = FakeServer((418, b"teapot"))
        with self.assertRaises(GalonError) as ctx:
            s.client().jobs.get("x")
        self.assertEqual(ctx.exception.code, "http_418")

    def test_backoff_and_retry_after(self):
        self.assertEqual([backoff(i, lambda: 1.0) for i in (0, 1, 2, 10)], [0.5, 1.0, 2.0, 8.0])
        self.assertEqual(backoff(0, lambda: 0.0), 0.25)
        self.assertEqual(parse_retry_after("2"), 2.0)
        self.assertEqual(parse_retry_after("Thu, 01 Jan 1970 00:00:10 GMT", now=4.0), 6.0)
        self.assertIsNone(parse_retry_after("soon"))


class Keys(unittest.TestCase):
    def test_project_routes_and_secret_hygiene(self):
        s = FakeServer((201, {"api_key": "gln_test_new"}))
        g = Galon("gln_test_secret_value", base_url="https://api.test/v1", transport=s.transport, sleep=s.sleep)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GALON_PROJECT_ID", None)
            with self.assertRaises(ValueError):
                Galon("gln_test_x", transport=s.transport).api_keys.list()
        g.api_keys.create({"scopes": ["mail:send"], "environment": "test", "name": "production",
                           "restricted_domain": "mail.example"}, project_id="p 9")
        self.assertEqual(s.seen[-1]["url"], "https://api.test/v1/projects/p%209/keys")
        self.assertEqual(s.seen[-1]["body"], {"scopes": ["mail:send"], "environment": "test",
                                               "name": "production", "restricted_domain": "mail.example"})
        self.assertNotIn("gln_test_secret_value", repr(g) + repr(g.http) + str(vars(g.http)))

    def test_key_from_environment_or_refused(self):
        with mock.patch.dict(os.environ, {"GALON_API_KEY": ""}):
            with self.assertRaises(ValueError):
                Galon()
        s = FakeServer((200, {}))
        with mock.patch.dict(os.environ, {"GALON_API_KEY": "gln_test_from_env"}):
            Galon(base_url="https://api.test/v1", transport=s.transport).jobs.get("j")
        self.assertEqual(s.seen[0]["headers"]["Authorization"], "Bearer gln_test_from_env")


class Webhooks(unittest.TestCase):
    def test_server_signed_vectors(self):
        v = spec("webhook_vectors.json")
        for case in v["cases"]:
            run = lambda: verify_webhook(case["body"], {"Galon-Signature": case["header"]}, secret=v["secret"], now=case["now"])
            if case["valid"]:
                self.assertEqual(run()["type"], json.loads(case["body"])["type"], case["name"])
            else:
                with self.assertRaises(GalonWebhookVerificationError, msg=case["name"]):
                    run()
        first = v["cases"][0]
        event = FakeServer().client().webhooks.verify(first["body"].encode("utf-8"), {"galon-signature": [first["header"]]},
                                                      secret=v["secret"], now=first["now"])
        self.assertEqual(event["id"], "e" * 64)
        with self.assertRaises(GalonWebhookVerificationError):
            verify_webhook(first["body"], {}, secret=v["secret"])
        with self.assertRaises(GalonWebhookVerificationError):
            verify_webhook(first["body"], signature=first["header"], secret="nope")

    def test_version_exported(self):
        self.assertEqual(galon.__version__, galon.VERSION)


if __name__ == "__main__":
    unittest.main()
