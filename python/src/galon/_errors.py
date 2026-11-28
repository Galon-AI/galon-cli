"""Typed errors. Every API failure is a ``GalonError``; the subclass tells what to do next."""
from __future__ import annotations

from typing import Any, Dict, Optional


class GalonError(Exception):
    def __init__(self, message: str, *, status: Optional[int] = None, code: str = "galon_error",
                 body: Any = None, headers: Optional[Dict[str, str]] = None,
                 retry_after: Optional[float] = None,
                 next_action: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.body = body
        self.headers = headers or {}
        self.retry_after = retry_after
        #: What to do next, from the API: ``{"code", "hint", "docs_url", "console_url"?}`` (None if absent).
        self.next_action = next_action

    def __repr__(self) -> str:
        return "%s(status=%r, code=%r, message=%r)" % (type(self).__name__, self.status, self.code, self.message)


class GalonValidationError(GalonError):
    """400, 413, 422: repair the request before sending it again."""


class GalonAuthenticationError(GalonError):
    """401: missing, invalid, revoked or expired key."""


class GalonPermissionError(GalonError):
    """403: valid key without the scope (for example ``mail:send``)."""


class GalonNotFoundError(GalonError):
    """404: not visible from this key's tenant, project and environment."""


class GalonConflictError(GalonError):
    """409: idempotency or state conflict. Do not change the intent under the same key."""

    @property
    def is_idempotency_conflict(self) -> bool:
        return self.code == "idempotency_conflict"


class GalonRateLimitError(GalonError):
    """429: quota or rate limit. ``retry_after`` (seconds) carries the server delay when present."""


class GalonServerError(GalonError):
    """5xx: temporary failure on Galon's side, after the automatic retries."""


class GalonConnectionError(GalonError):
    """The request never got an HTTP answer (network, DNS, timeout)."""


class GalonWebhookVerificationError(GalonError):
    """A webhook payload whose signature, timestamp or format does not verify."""


def _detail(body: Any):
    if isinstance(body, dict):
        inner = body.get("detail", body.get("error", body))
        if isinstance(inner, dict):
            code = inner.get("code") if isinstance(inner.get("code"), str) else None
            message = inner.get("message") if isinstance(inner.get("message"), str) else None
            return code, message
        if isinstance(inner, str):
            return None, inner
    return None, None


def _next_action(body: Any) -> Optional[Dict[str, Any]]:
    """``detail.next_action``, else a top-level ``next_action`` (when ``detail`` is not an object)."""
    if not isinstance(body, dict):
        return None
    detail = body.get("detail")
    for candidate in ((detail.get("next_action") if isinstance(detail, dict) else None), body.get("next_action")):
        if isinstance(candidate, dict) and isinstance(candidate.get("code"), str) \
                and isinstance(candidate.get("hint"), str):
            return dict(candidate)
    return None


def error_from_response(status: int, body: Any, headers: Dict[str, str],
                        retry_after: Optional[float] = None) -> GalonError:
    code, message = _detail(body)
    kw = dict(status=status, code=code or "http_%d" % status, body=body, headers=headers,
              retry_after=retry_after, next_action=_next_action(body))
    message = message or "Galon API answered HTTP %d" % status
    if status == 401:
        return GalonAuthenticationError(message, **kw)
    if status == 403:
        return GalonPermissionError(message, **kw)
    if status == 404:
        return GalonNotFoundError(message, **kw)
    if status == 409:
        return GalonConflictError(message, **kw)
    if status == 429:
        return GalonRateLimitError(message, **kw)
    if status >= 500:
        return GalonServerError(message, **kw)
    if status in (400, 413, 422):
        return GalonValidationError(message, **kw)
    return GalonError(message, **kw)
