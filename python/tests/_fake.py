"""Fake Galon server: an injected transport, no socket, no network."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
SPEC = ROOT.parent / "spec"

from galon import Galon  # noqa: E402


def spec(name):
    return json.loads((SPEC / name).read_text(encoding="utf-8"))


class FakeServer:
    """Answers from a queue (the last answer repeats) and records every request."""

    def __init__(self, *answers):
        self.answers = list(answers) or [(200, {}, {})]
        self.seen = []
        self.sleeps = []

    def transport(self, method, url, headers, body, timeout):
        self.seen.append({"method": method, "url": url, "headers": dict(headers),
                          "body": json.loads(body.decode("utf-8")) if body else None})
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        status, payload, headers = answer if len(answer) == 3 else (answer[0], answer[1], {})
        raw = b"" if payload is None else (payload if isinstance(payload, bytes) else json.dumps(payload).encode())
        return status, headers, raw

    def sleep(self, seconds):
        self.sleeps.append(seconds)

    def client(self, **extra):
        counter = iter(range(1, 10 ** 6))
        options = dict(base_url="https://api.test/v1", project_id="p_1", transport=self.transport,
                       sleep=self.sleep, idempotency_key=lambda: "idem-%d" % next(counter))
        options.update(extra)
        return Galon(options.pop("api_key", "gln_test_fake"), **options)


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GALON_")}
