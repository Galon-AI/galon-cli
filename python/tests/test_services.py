"""Per-service namespaces (sdks/spec/services.json) against the fake server: no socket, no network."""
import unittest
import urllib.parse

from _fake import FakeServer, spec

from galon import GalonNotFoundError, GalonValidationError
from galon._generated_services import SERVICE_RESOURCES

SERVICES = spec("services.json")


def _arguments(route):
    values = ["v%d/x" % i for i, _ in enumerate(route["params"], 1)]
    path = route["path"]
    for name, value in zip(route["params"], values):
        path = path.replace("{" + name + "}", urllib.parse.quote(value, safe=""))
    return values, path


class ServiceRoutes(unittest.TestCase):
    def test_every_route_is_a_method_with_its_verb_path_and_payload(self):
        for route in SERVICES["routes"]:
            with self.subTest(route=route["namespace"] + "." + route["method"]):
                server = FakeServer((200, {"ok": True}))
                galon = server.client()
                values, path = _arguments(route)
                fn = getattr(getattr(galon, route["namespace"]), route["method"])
                payload = {"limit": 2} if route["query"] else {"name": "demo"}
                result = fn(*values, payload) if (route["body"] or route["query"]) else fn(*values)
                self.assertEqual(result, {"ok": True})
                seen = server.seen[0]
                self.assertEqual(seen["method"], route["http"])
                url = "https://api.test/v1" + path + ("?limit=2" if route["query"] else "")
                self.assertEqual(seen["url"], url)
                self.assertEqual(seen["body"], payload if route["body"] else None)
                self.assertEqual("Idempotency-Key" in seen["headers"], route["http"] not in ("GET", "HEAD"))
                self.assertEqual(seen["headers"]["Authorization"], "Bearer gln_test_fake")

    def test_no_public_method_outside_the_manifest(self):
        declared = {(r["namespace"], r["method"]) for r in SERVICES["routes"]}
        for namespace, cls in SERVICE_RESOURCES.items():
            public = {m for m in vars(cls) if not m.startswith("_")}
            self.assertEqual({(namespace, m) for m in public} - declared, set(), namespace)
        self.assertEqual(set(SERVICE_RESOURCES), set(SERVICES["namespaces"]))

    def test_namespaces_do_not_shadow_the_generated_resources(self):
        from galon.resources import RESOURCES
        self.assertEqual(set(SERVICE_RESOURCES) & set(RESOURCES), set())


class ServiceBehaviour(unittest.TestCase):
    def test_geocode_sends_the_query_and_returns_json(self):
        server = FakeServer((200, {"results": [{"lat": 51.5, "lon": -0.12}]}))
        out = server.client().geo.geocode_address({"q": "10 Downing Street, London", "country": "GB"})
        self.assertEqual(out["results"][0]["lat"], 51.5)
        self.assertEqual(server.seen[0]["method"], "GET")
        self.assertIn("q=10+Downing+Street%2C+London", server.seen[0]["url"])
        self.assertIn("country=GB", server.seen[0]["url"])

    def test_a_mutation_reuses_its_idempotency_key_on_retry(self):
        server = FakeServer((503, {"detail": {"code": "busy"}}), (201, {"id": "inst_1"}))
        out = server.client().compute.create_compute_instance({"flavor": "small"}, idempotency_key="vm-42")
        self.assertEqual(out, {"id": "inst_1"})
        self.assertEqual([s["headers"]["Idempotency-Key"] for s in server.seen], ["vm-42", "vm-42"])

    def test_errors_are_typed(self):
        server = FakeServer((404, {"detail": {"code": "not_found", "message": "no"}}))
        with self.assertRaises(GalonNotFoundError):
            server.client().backend.get_database("db_1")

    def test_an_empty_path_parameter_is_refused_before_any_request(self):
        server = FakeServer((200, {}))
        with self.assertRaises(ValueError):
            server.client().search_indexes.get_document("products", "")
        self.assertEqual(server.seen, [])

    def test_a_validation_error_keeps_its_code(self):
        server = FakeServer((400, {"detail": {"code": "query_invalid", "message": "q"}}))
        with self.assertRaises(GalonValidationError) as ctx:
            server.client().geo.reverse_geocode({"lat": "x"})
        self.assertEqual(ctx.exception.code, "query_invalid")


if __name__ == "__main__":
    unittest.main()
