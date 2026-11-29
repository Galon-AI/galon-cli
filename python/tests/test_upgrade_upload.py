"""`galon upgrade` asks the channel that installed it; `galon storage put` sends large files in parts and resumes.

No network: urllib's opener is replaced by a fake Galon API + upload address (the same contract as the public
OpenAPI: POST /storage/buckets/{id}/uploads, then the capability URL: PUT, or /multipart, /parts, /parts/{n},
/complete; then POST /storage/uploads/{id}/commit).
"""
import hashlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from urllib import error as urlerror

import _fake  # noqa: F401  (puts src/ on sys.path)

from galon import cli_complete as C

G = C._extension()
KEY = "gln_test_" + "a" * 43
T0 = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


class _Answer:
    def __init__(self, status, value):
        self.status = status
        self._raw = b"" if value is None else json.dumps(value).encode("utf-8")
        self.headers = {}

    def read(self, n=-1):
        return self._raw if n is None or n < 0 else self._raw[:n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _body(req):
    data = req.data
    if data is None:
        return b""
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    return b"".join(data)


def _headers(req):
    return {k.lower(): v for k, v in req.header_items()}


class FakeGalon:
    """API (https://api.test/v1) + upload address (https://up.test/t/<capability>), in memory."""

    def __init__(self, part_size=1024, single_limit=2048, multipart_open=True):
        self.part_size, self.single_limit, self.multipart_open = part_size, single_limit, multipart_open
        self.uploads = {}          # idempotency key -> upload
        self.caps = {}             # capability token -> (upload, expires_at)
        self.seen = []
        self.now = T0
        self.fail = []             # callables(req) -> exception or (status, value) or None, consumed in order
        self.expire_next_part = False

    # ----------------------------------------------------------------------------------- the fake transport
    def opener(self, req, timeout=None):
        url, method, headers = req.full_url, req.get_method(), _headers(req)
        body = _body(req)
        self.seen.append((method, url, headers, len(body)))
        for f in list(self.fail):
            got = f(method, url)
            if got is not None:
                self.fail.remove(f)
                if isinstance(got, BaseException):
                    raise got
                return self._answer(url, *got)
        if url.startswith("https://api.test/v1/"):
            assert headers.get("authorization") == "Bearer " + KEY
            return self._answer(url, *self.api(method, url[len("https://api.test/v1"):], headers, body))
        if url.startswith("https://up.test/t/"):
            assert "authorization" not in headers, "the API key must never reach the upload address"
            return self._answer(url, *self.transfer(method, url[len("https://up.test/t/"):], headers, body))
        raise AssertionError(url)

    def _answer(self, url, status, value):
        if status >= 400:
            raise urlerror.HTTPError(url, status, "x", {}, io.BytesIO(json.dumps(value or {}).encode("utf-8")))
        return _Answer(status, value)

    # ----------------------------------------------------------------------------------- the API
    def _capability(self, up):
        token = "cap%d" % (len(self.caps) + 1)
        expires = self.now + timedelta(seconds=300)
        self.caps[token] = (up, expires)
        return {"schema": "galon.object.upload-capability.v1", "id": "cap_" + "0" * 32, "method": "PUT",
                "url": "https://up.test/t/" + token, "expires_at": expires.isoformat().replace("+00:00", "Z"),
                "headers": {"content-length": str(up["size"]), "if-none-match": "*",
                            "x-galon-checksum-sha256": up["checksum"][len("sha256:"):]}}

    def api(self, method, path, headers, body):
        if method == "GET" and path == "/storage/limits":
            return 200, {"schema": "galon.storage.limits.v1", "single_upload_bytes": self.single_limit,
                         "part_size_bytes": self.part_size, "parts_max": 10000, "limits": [], "gauges": []}
        if method == "POST" and path.startswith("/storage/buckets/") and path.endswith("/uploads"):
            value = json.loads(body.decode("utf-8"))
            idem = headers["idempotency-key"]
            up = self.uploads.get(idem)
            if up is None:
                up = self.uploads[idem] = {"id": "upl_%032x" % (len(self.uploads) + 1), "key": value["key"],
                                           "size": value["size_bytes"], "checksum": value["checksum"],
                                           "bytes": None, "parts": {}, "multipart": False, "committed": None,
                                           "begins": 0}
            up["begins"] += 1
            upload = {"id": up["id"], "key": up["key"], "size_bytes": up["size"], "checksum": up["checksum"]}
            if up["committed"]:
                return 200, {"upload": upload, "capability": None, "commit": up["committed"], "replayed": True}
            return (200 if up["begins"] > 1 else 201), {"upload": upload, "capability": self._capability(up),
                                                        "commit": None, "replayed": up["begins"] > 1}
        if method == "POST" and path.startswith("/storage/uploads/") and path.endswith("/commit"):
            up = next(u for u in self.uploads.values() if u["id"] == path.split("/")[3])
            if up["bytes"] is None:
                return 412, {"detail": {"code": "storage_precondition_failed"}}
            if "sha256:" + hashlib.sha256(up["bytes"]).hexdigest() != up["checksum"]:
                return 422, {"detail": {"code": "storage_checksum_mismatch"}}
            up["committed"] = {"object": {"id": "obj_1", "key": up["key"], "size_bytes": up["size"]}}
            return 201, up["committed"]
        raise AssertionError((method, path))

    # ----------------------------------------------------------------------------------- the upload address
    def _count(self, up):
        return -(-up["size"] // self.part_size)

    def _view(self, up):
        return {"schema": "galon.object.multipart.v1", "size_bytes": up["size"], "part_size_bytes": self.part_size,
                "parts_count": self._count(up), "uploaded_parts": sorted(up["parts"])}

    def transfer(self, method, rest, headers, body):
        token, _, suffix = rest.partition("/")
        up, expires = self.caps[token]
        if self.now >= expires:
            return 412, {"detail": {"code": "storage_precondition_failed"}}
        if method == "PUT" and not suffix:
            assert int(headers["content-length"]) == len(body) == up["size"]
            if hashlib.sha256(body).hexdigest() != headers["x-galon-checksum-sha256"]:
                return 422, {"detail": {"code": "storage_checksum_mismatch"}}
            if up["bytes"] is not None:
                return 412, {"detail": {"code": "storage_precondition_failed"}}
            up["bytes"] = body
            return 201, None
        if not self.multipart_open:
            return 404, {"detail": {"code": "not_found"}}
        if method == "POST" and suffix == "multipart":
            if up["bytes"] is not None:
                return 409, {"detail": {"code": "storage_multipart_already_completed"}}
            new = not up["multipart"]
            up["multipart"] = True
            return (201 if new else 200), self._view(up)
        if method == "GET" and suffix == "parts":
            return 200, self._view(up)
        if method == "PUT" and suffix.startswith("parts/"):
            if self.expire_next_part:
                self.expire_next_part = False
                return 412, {"detail": {"code": "storage_precondition_failed"}}
            n = int(suffix.split("/")[1])
            count = self._count(up)
            want = self.part_size if n < count else up["size"] - self.part_size * (count - 1)
            if int(headers["content-length"]) != want or len(body) != want:
                return 412, {"detail": {"code": "storage_multipart_part_size_invalid"}}
            if hashlib.sha256(body).hexdigest() != headers["x-galon-checksum-sha256"]:
                return 422, {"detail": {"code": "storage_checksum_mismatch"}}
            up["parts"][n] = body
            return 200, {"part_number": n, "size_bytes": want}
        if method == "POST" and suffix == "complete":
            if sorted(up["parts"]) != list(range(1, self._count(up) + 1)):
                return 409, {"detail": {"code": "storage_multipart_incomplete"}}
            up["bytes"] = b"".join(up["parts"][n] for n in sorted(up["parts"]))
            return 200, {"status": "stored"}
        raise AssertionError((method, suffix))

    # ----------------------------------------------------------------------------------- helpers
    def parts_sent(self):
        return [int(u.rsplit("/", 1)[1]) for m, u, _, _ in self.seen if m == "PUT" and "/parts/" in u]

    def run(self, argv, tty=False):
        out = io.StringIO()
        err = _Tty() if tty else io.StringIO()
        code = C.main(["--api", "https://api.test"] + argv, env={"GALON_API_KEY": KEY}, stdout=out, stderr=err,
                      opener=self.opener, now=lambda: self.now, sleep=lambda s: None)
        return code, out.getvalue(), err.getvalue()


class _Tty(io.StringIO):
    def isatty(self):
        return True


def _file(size, seed=b"galon"):
    data = (hashlib.sha256(seed).digest() * (size // 32 + 1))[:size]
    f = tempfile.NamedTemporaryFile(delete=False, suffix=".bin")
    f.write(data)
    f.close()
    return f.name, data


class StorageUpload(unittest.TestCase):
    def setUp(self):
        self.saved = (C.SINGLE_PUT_BYTES, C.PART_BYTES)
        C.SINGLE_PUT_BYTES, C.PART_BYTES = 2048, 1024        # the platform's 256 MiB / 64 MiB, scaled down
        self.files = []

    def tearDown(self):
        C.SINGLE_PUT_BYTES, C.PART_BYTES = self.saved
        for name in self.files:
            os.unlink(name)

    def file(self, size):
        name, data = _file(size)
        self.files.append(name)
        return name, data

    def test_small_file_is_one_put_without_the_api_key(self):
        s = FakeGalon()
        name, data = self.file(1500)
        code, out, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name, "--key", "a.bin"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["object"]["id"], "obj_1")
        up = next(iter(s.uploads.values()))
        self.assertEqual(up["bytes"], data)
        self.assertEqual(up["checksum"], "sha256:" + hashlib.sha256(data).hexdigest())   # SHA-256 at begin
        self.assertEqual(s.parts_sent(), [])
        self.assertNotIn("multipart", " ".join(u for _, u, _, _ in s.seen))

    def test_small_file_is_exactly_three_requests(self):
        s = FakeGalon()
        name, _ = self.file(12)
        code, _, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        self.assertEqual([(m, u.split("/")[2]) for m, u, _, _ in s.seen],
                         [("POST", "api.test"), ("PUT", "up.test"), ("POST", "api.test")])
        # a capability without expires_at is not renewed in advance (only when the upload address refuses it)
        s2 = FakeGalon()
        real = s2._capability
        s2._capability = lambda up: {k: v for k, v in real(up).items() if k != "expires_at"}
        code, _, err = s2.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual((code, len(s2.seen)), (0, 3), err)
        self.assertEqual(C._instant("2026-11-29T12:00:00.123Z"), T0)
        self.assertEqual(C._instant("2026-11-29T12:00:00"), T0)

    def test_large_file_goes_in_parts(self):
        s = FakeGalon()
        name, data = self.file(5 * 1024 + 300)                    # 6 parts, the last one smaller
        code, out, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        up = next(iter(s.uploads.values()))
        self.assertEqual(up["bytes"], data)
        self.assertEqual(s.parts_sent(), [1, 2, 3, 4, 5, 6])
        methods = [(m, u.split("/t/")[1].split("/", 1)[-1]) for m, u, _, _ in s.seen if "/t/" in u]
        self.assertEqual(methods[0], ("POST", "multipart"))
        self.assertEqual(methods[-1], ("POST", "complete"))
        self.assertTrue(s.seen[-1][1].endswith("/commit"))

    def test_resume_after_interruption_sends_only_missing_parts(self):
        s = FakeGalon()
        name, data = self.file(4 * 1024)

        def stop_at_part_3(method, url):
            if method == "PUT" and url.endswith("/parts/3"):
                return KeyboardInterrupt()
            return None
        s.fail.append(stop_at_part_3)
        code, _, err = s.run(["storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 130)
        self.assertIn("Run the same command again to resume", err)
        self.assertEqual(s.parts_sent(), [1, 2, 3])
        s.seen.clear()
        code, out, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        self.assertEqual(s.parts_sent(), [3, 4])                  # 1 and 2 were kept
        self.assertEqual(len(s.uploads), 1)                       # the same upload (same Idempotency-Key)
        self.assertEqual(next(iter(s.uploads.values()))["bytes"], data)

    def test_capability_is_renewed_before_it_expires_and_when_refused(self):
        s = FakeGalon()
        name, data = self.file(4 * 1024)
        ticks = iter([0, 0, 0, 290])                              # then 290 s: less than the margin is left

        def run(argv):
            out, err = io.StringIO(), io.StringIO()

            def now():
                s.now = T0 + timedelta(seconds=next(ticks, 290))
                return s.now
            code = C.main(["--api", "https://api.test"] + argv, env={"GALON_API_KEY": KEY}, stdout=out,
                          stderr=err, opener=s.opener, now=now, sleep=lambda x: None)
            return code, out.getvalue(), err.getvalue()
        code, _, err = run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        up = next(iter(s.uploads.values()))
        self.assertGreaterEqual(up["begins"], 2)                  # renewed by replaying begin: same upload
        self.assertEqual(up["bytes"], data)
        # A capability the platform refuses (expired): renewed, the part is sent again.
        s2 = FakeGalon()
        s2.expire_next_part = True
        code, _, err = s2.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        self.assertEqual(next(iter(s2.uploads.values()))["begins"], 2)
        self.assertEqual(s2.parts_sent(), [1, 1, 2, 3, 4])

    def test_network_failure_on_a_part_is_retried(self):
        s = FakeGalon()
        name, data = self.file(3 * 1024)

        def once(method, url):
            return urlerror.URLError("reset") if url.endswith("/parts/2") else None
        s.fail.append(once)
        code, _, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        self.assertEqual(s.parts_sent(), [1, 2, 2, 3])

    def test_already_stored_file_is_not_sent_again(self):
        s = FakeGalon()
        name, _ = self.file(3 * 1024)
        self.assertEqual(s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])[0], 0)
        s.seen.clear()
        code, out, err = s.run(["--json", "storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, 0, err)
        self.assertEqual([m for m, u, _, _ in s.seen if "/t/" in u], [])

    def test_multipart_closed_is_a_clear_error(self):
        s = FakeGalon(multipart_open=False)
        name, _ = self.file(3 * 1024)
        code, _, err = s.run(["storage", "put", "bkt_" + "1" * 32, name])
        self.assertEqual(code, C.EXIT["api_error"])
        self.assertIn("multipart upload", err)

    def test_over_5_gib_is_refused_before_any_request(self):
        saved = C.MAX_UPLOAD_BYTES
        C.MAX_UPLOAD_BYTES = 1000
        try:
            s = FakeGalon()
            name, _ = self.file(1001)
            code, _, err = s.run(["storage", "put", "bkt_" + "1" * 32, name])
        finally:
            C.MAX_UPLOAD_BYTES = saved
        self.assertEqual(code, C.EXIT["usage"])
        self.assertEqual(s.seen, [])
        self.assertEqual(C.MAX_UPLOAD_BYTES, 5 * 1024 ** 3)

    def test_progress_bar_on_a_terminal_only(self):
        s = FakeGalon()
        name, _ = self.file(3 * 1024)
        code, _, err = s.run(["storage", "put", "bkt_" + "1" * 32, name], tty=True)
        self.assertEqual(code, 0, err)
        self.assertIn("Uploading 100% [########################]", err)
        self.assertIn("/s", err)
        self.assertIn("left", err)
        s2 = FakeGalon()
        code, _, err = s2.run(["storage", "put", "bkt_" + "1" * 32, name, "--no-progress"], tty=True)
        self.assertNotIn("Uploading", err)
        code, _, err = FakeGalon().run(["storage", "put", "bkt_" + "1" * 32, name])
        self.assertNotIn("Uploading", err)

    def test_platform_defaults(self):
        self.assertEqual(self.saved, (256 * 1024 ** 2, 64 * 1024 ** 2))
        self.assertEqual(C.PARTS_MAX, 10000)
        self.assertLessEqual(C.CAPABILITY_MARGIN_S, 120)


class ProgressLine(unittest.TestCase):
    def test_line(self):
        line = C.progress_line("Uploading", 512 * 1024 ** 2, 1024 ** 3, 0, 10.0, width=10)
        self.assertEqual(line, "Uploading  50% [#####-----] 512.0 MiB / 1.0 GiB  51.2 MiB/s  0:10 left")
        # resumed at 50 %: the speed counts only the bytes sent by this run
        line = C.progress_line("Uploading", 768 * 1024 ** 2, 1024 ** 3, 512 * 1024 ** 2, 10.0, width=10)
        self.assertIn("25.6 MiB/s", line)
        self.assertIn("0:10 left", line)
        self.assertIn("--:-- left", C.progress_line("Uploading", 0, 100, 0, 0.0))
        self.assertEqual(C._duration(3725), "1:02:05")


class Upgrade(unittest.TestCase):
    def test_channel_of_the_installation(self):
        ch = G.install_channel
        self.assertEqual(ch("/usr/bin/python3", False), "pip")
        self.assertEqual(ch("/usr/lib/node_modules/@galon-ai/cli-linux-x64/bin/galon", True), "npm")
        self.assertEqual(ch("C:\\Users\\a\\AppData\\Roaming\\npm\\node_modules\\@galon-ai\\cli-win32-x64\\bin\\galon.exe",
                            True), "npm")
        self.assertEqual(ch("/opt/homebrew/Cellar/galon/1.0.2/bin/galon", True), "brew")
        self.assertEqual(ch("/home/linuxbrew/.linuxbrew/Cellar/galon/1.0.2/bin/galon", True), "brew")
        self.assertEqual(ch("/usr/local/bin/galon", True), "binary")
        self.assertEqual(ch("C:\\Users\\a\\AppData\\Local\\Microsoft\\WinGet\\Packages\\GalonAI.Galon\\galon.exe",
                            True), "binary")
        self.assertEqual(ch("/x/node_modules/@galon-ai/cli-linux-x64/bin/galon", False), "pip")
        self.assertEqual(G.upgrade_channels("/usr/lib/node_modules/@galon-ai/cli-linux-x64/bin/galon", True),
                         ["npm install -g @galon-ai/cli"])
        self.assertEqual(G.upgrade_channels("/usr/bin/python3", False), ["pip install --upgrade galon"])

    REGISTRY = {
        G.PYPI_JSON: {"info": {"version": "1.0.9"}},
        G.NPM_LATEST: {"version": "1.0.3"},
        G.BREW_FORMULA: 'class Galon < Formula\n  version "1.0.2"\nend\n',
        G.GITHUB_LATEST: {"tag_name": "v1.0.4", "draft": False, "prerelease": False,
                          "assets": [{"name": "galon-1.0.4-linux-x64.tar.gz"}]},
    }

    def fetch(self, asked):
        def fetch(url, maximum, label):
            asked.append(url)
            value = self.REGISTRY[url]
            return (value if isinstance(value, str) else json.dumps(value)).encode("utf-8")
        return fetch

    def test_each_channel_reads_its_own_registry_only(self):
        for channel, want, url in (("pip", "1.0.9", G.PYPI_JSON), ("npm", "1.0.3", G.NPM_LATEST),
                                   ("brew", "1.0.2", G.BREW_FORMULA), ("binary", "1.0.4", G.GITHUB_LATEST)):
            asked = []
            self.assertEqual(G.latest_of(channel, self.fetch(asked), "linux-x64"), want, channel)
            self.assertEqual(asked, [url], channel)

    def test_never_a_version_this_channel_cannot_install(self):
        asked = []
        self.assertIsNone(G.latest_of("binary", self.fetch(asked), "win32-x64"))      # no archive for this machine
        saved = dict(self.REGISTRY)
        try:
            self.REGISTRY[G.NPM_LATEST] = {"version": "0.0.0-stage"}
            self.assertIsNone(G.latest_of("npm", self.fetch([])))
            self.REGISTRY[G.GITHUB_LATEST] = dict(saved[G.GITHUB_LATEST], prerelease=True)
            self.assertIsNone(G.latest_of("binary", self.fetch([]), "linux-x64"))
        finally:
            self.REGISTRY.clear()
            self.REGISTRY.update(saved)

    def run_upgrade(self, argv):
        asked = []

        def opener(req, timeout=None):
            asked.append(req.full_url)
            value = self.REGISTRY[req.full_url]
            return _Raw((value if isinstance(value, str) else json.dumps(value)).encode("utf-8"))
        out, err = io.StringIO(), io.StringIO()
        code = C.main(argv, env={}, stdout=out, stderr=err, opener=opener)
        return code, out.getvalue(), err.getvalue(), asked

    def test_command(self):
        saved = C.VERSION
        C.VERSION = "1.0.3"
        try:
            code, out, err, asked = self.run_upgrade(["--json", "upgrade", "--channel", "npm"])
            self.assertEqual(code, 0, err)
            view = json.loads(out)
            self.assertEqual(asked, [G.NPM_LATEST])                # PyPI's 1.0.9 is never looked at
            self.assertEqual((view["latest"], view["up_to_date"], view["channel"]), ("1.0.3", True, "npm"))
            code, out, err, asked = self.run_upgrade(["upgrade", "--channel", "pip"])
            self.assertEqual(code, 0, err)
            self.assertIn("galon 1.0.9 is available on PyPI", out)
            self.assertIn("pip install --upgrade galon", out)
            self.assertNotIn("npm", out)
            code, out, err, asked = self.run_upgrade(["--json", "upgrade", "--channel", "brew"])
            self.assertEqual(json.loads(out)["up_to_date"], True)   # the tap still has 1.0.2
        finally:
            C.VERSION = saved


class _Raw(_Answer):
    def __init__(self, raw):
        self.status, self._raw, self.headers = 200, raw, {}


if __name__ == "__main__":
    unittest.main()
