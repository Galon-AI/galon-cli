"""Webhook verification.

Galon signs ``timestamp + "." + raw body`` with HMAC-SHA256, the key being the endpoint's signing
secret (``whsec_...``) as UTF-8, and sends::

    Galon-Signature: t=<unix seconds>,v1=<hex>
    Galon-Event-Id: <id>

Verify the RAW body before parsing it, then deduplicate on ``Galon-Event-Id``.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Dict, List, Mapping, Optional, Tuple, Union

from ._errors import GalonWebhookVerificationError

SIGNATURE_HEADER = "Galon-Signature"
EVENT_ID_HEADER = "Galon-Event-Id"
DEFAULT_TOLERANCE_SECONDS = 300


def _fail(message: str, code: str) -> "GalonWebhookVerificationError":
    return GalonWebhookVerificationError(message, code=code)


def parse_signature_header(value: str) -> Tuple[int, List[str]]:
    """Parses ``t=...,v1=...[,v1=...]``. Several v1 values are accepted (secret rotation)."""
    timestamp: Optional[int] = None
    signatures: List[str] = []
    for part in str(value or "").split(","):
        key, sep, val = part.partition("=")
        if not sep:
            continue
        key, val = key.strip(), val.strip()
        if key == "t" and val.isdigit():
            timestamp = int(val)
        elif key == "v1" and val:
            signatures.append(val.lower())
    if timestamp is None or not signatures:
        raise _fail("Malformed Galon-Signature header", "webhook_signature_malformed")
    return timestamp, signatures


def compute_signature(secret: str, timestamp: int, payload: Union[str, bytes]) -> str:
    body = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
    message = str(int(timestamp)).encode("ascii") + b"." + body
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def _header(headers: Optional[Mapping[str, Any]], name: str) -> Optional[str]:
    for key, value in (headers or {}).items():
        if str(key).lower() == name.lower():
            return value[0] if isinstance(value, (list, tuple)) else value
    return None


def verify_webhook(payload: Union[str, bytes], headers: Optional[Mapping[str, Any]] = None, *,
                   secret: str, signature: Optional[str] = None,
                   tolerance: int = DEFAULT_TOLERANCE_SECONDS, now: Optional[float] = None) -> Dict[str, Any]:
    """Verifies and returns the parsed event; raises GalonWebhookVerificationError otherwise."""
    if not secret or not str(secret).startswith("whsec_"):
        raise _fail("Webhook secret must start with whsec_", "webhook_secret_invalid")
    raw = signature or _header(headers, SIGNATURE_HEADER)
    if not raw:
        raise _fail("Missing Galon-Signature header", "webhook_signature_missing")
    timestamp, signatures = parse_signature_header(raw)
    current = int(time.time() if now is None else now)
    if abs(current - timestamp) > tolerance:
        raise _fail("Webhook timestamp outside the tolerance window", "webhook_timestamp_out_of_tolerance")
    expected = compute_signature(secret, timestamp, payload)
    if not any(hmac.compare_digest(expected, s) for s in signatures):
        raise _fail("Webhook signature does not match", "webhook_signature_mismatch")
    try:
        text = payload if isinstance(payload, str) else bytes(payload).decode("utf-8")
        return json.loads(text)
    except (UnicodeDecodeError, ValueError):
        raise _fail("Webhook body is not JSON", "webhook_body_invalid") from None
