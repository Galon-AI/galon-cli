"""The one HTTP layer every resource goes through (standard library only).

Authentication, Idempotency-Key, JSON, typed errors, timeouts and retries on 429/5xx/network
errors with a growing delay. Resources stay one line per method, so a new field or route
never touches this file.
"""
from __future__ import annotations

import email.utils
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

from ._errors import GalonConnectionError, error_from_response

VERSION = "1.0.0"
DEFAULT_BASE_URL = "https://api.galon.ai/v1"
MAX_SERVER_DELAY = 60.0

# transport(method, url, headers, body, timeout) -> (status, headers, body)
Transport = Callable[[str, str, Dict[str, str], Optional[bytes], float], Tuple[int, Dict[str, str], bytes]]


def _env(name: str) -> Optional[str]:
    value = (os.environ.get(name) or "").strip()
    return value or None


def urllib_transport(method: str, url: str, headers: Dict[str, str], body: Optional[bytes],
                     timeout: float) -> Tuple[int, Dict[str, str], bytes]:
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (https base URL)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in (error.headers or {}).items()}, error.read() or b""


def parse_retry_after(value: Optional[str], now: Optional[float] = None) -> Optional[float]:
    """Retry-After in seconds or as an HTTP date, in seconds; None when absent or unreadable."""
    if not value:
        return None
    try:
        seconds = float(value)
        return seconds if seconds >= 0 else None
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError):
        return None
    return max(0.0, when - (time.time() if now is None else now))


def backoff(attempt: int, rand: Optional[Callable[[], float]] = None) -> float:
    """Exponential delay (0.5 s, 1 s, 2 s ... capped at 8 s) with jitter in [50 %, 100 %]."""
    base = min(8.0, 0.5 * (2 ** attempt))
    return round(base * (0.5 + (rand or random.random)() / 2), 3)


class HttpClient:
    def __init__(self, api_key: Optional[str] = None, *, base_url: Optional[str] = None,
                 project_id: Optional[str] = None, max_retries: int = 2, timeout: float = 30.0,
                 transport: Optional[Transport] = None, sleep: Optional[Callable[[float], None]] = None,
                 idempotency_key: Optional[Callable[[], str]] = None) -> None:
        key = api_key or _env("GALON_API_KEY")
        if not key:
            raise ValueError("Missing Galon API key: pass api_key or set GALON_API_KEY.")
        # Held in a closure, not an attribute: vars(), repr() and debuggers never print it.
        self.__authorization = lambda: "Bearer " + key
        self.base_url = (base_url or _env("GALON_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.project_id = project_id or _env("GALON_PROJECT_ID")
        self.max_retries = max_retries
        self.timeout = timeout
        self._transport = transport or urllib_transport
        self._sleep = sleep or time.sleep
        self._new_key = idempotency_key or (lambda: str(uuid.uuid4()))

    def __repr__(self) -> str:  # never prints the key
        return "HttpClient(base_url=%r, project_id=%r, api_key='[redacted]')" % (self.base_url, self.project_id)

    def path(self, template: str, id: Optional[str] = None, project_id: Optional[str] = None) -> str:
        def fill(match: "re.Match[str]") -> str:
            if match.group(1) == "project_id":
                project = project_id or self.project_id
                if not project:
                    raise ValueError("This route needs a project_id: pass project_id or set GALON_PROJECT_ID.")
                return urllib.parse.quote(str(project), safe="")
            if not id:
                raise ValueError("This route needs an id.")
            return urllib.parse.quote(str(id), safe="")
        return re.sub(r"\{(\w+)\}", fill, template)

    def call(self, method: str, template: str, *, id: Optional[str] = None, body: Any = None,
             query: Optional[Mapping[str, Any]] = None, idempotency_key: Optional[str] = None,
             project_id: Optional[str] = None, headers: Optional[Mapping[str, str]] = None) -> Any:
        url = self.base_url + self.path(template, id, project_id)
        pairs = [(k, str(v).lower() if isinstance(v, bool) else str(v))
                 for k, v in (query or {}).items() if v is not None]
        if pairs:
            url += "?" + urllib.parse.urlencode(pairs)
        sent: Dict[str, str] = {"Authorization": self.__authorization(),
                                "Accept": "application/json",
                                "User-Agent": "galon-python/" + VERSION}
        sent.update(headers or {})
        if method not in ("GET", "HEAD"):
            # One key per logical call: every retry carries the same key, so a retry never sends twice.
            sent["Idempotency-Key"] = idempotency_key or self._new_key()
        payload = None
        if body is not None:
            sent["Content-Type"] = "application/json"
            payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

        attempt = 0
        while True:
            last = attempt >= self.max_retries
            try:
                status, got, raw = self._transport(method, url, dict(sent), payload, self.timeout)
            except (OSError, ValueError) as error:  # URLError, timeouts, connection resets
                if last:
                    raise GalonConnectionError("Could not reach the Galon API: %s" % type(error).__name__,
                                               code="connection_error") from error
                self._sleep(backoff(attempt))
                attempt += 1
                continue
            got = {k.lower(): v for k, v in (got or {}).items()}
            text = raw.decode("utf-8", "replace") if raw else ""
            try:
                parsed: Any = json.loads(text) if text else None
            except ValueError:
                parsed = text
            if 200 <= status < 300:
                return parsed
            retry_after = parse_retry_after(got.get("retry-after"))
            if (status == 429 or status >= 500) and not last:
                self._sleep(min(MAX_SERVER_DELAY, retry_after if retry_after is not None else backoff(attempt)))
                attempt += 1
                continue
            raise error_from_response(status, parsed, got, retry_after)
