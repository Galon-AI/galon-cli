"""Convenience send parameters (from, to, reply_to, scheduled_at...) -> the body Galon's POST /emails accepts.

The only renames live in this file. The contract served on 27/10/2026 names the single
recipient ``to_email`` and the sender ``from_email``; lot A (``to`` as a list, cc, bcc,
attachments, headers, scheduled_at) is not frozen yet, so every other field passes through
untouched (camelCase keys become snake_case). When lot A freezes, the change is a line here.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Mapping

_OPAQUE = {"headers", "tags", "attachments"}


def _snake(key: str) -> str:
    return re.sub(r"[A-Z]", lambda m: "_" + m.group(0).lower(), key)


def _deep_snake(value: Any) -> Any:
    if isinstance(value, list):
        return [_deep_snake(v) for v in value]
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            if v is None:
                continue
            key = _snake(str(k))
            out[key] = v if key in _OPAQUE else _deep_snake(v)
        return out
    return value


def _one(value: Any) -> Any:
    return value[0] if isinstance(value, (list, tuple)) and len(value) == 1 else value


def serialize_email(params: Mapping[str, Any]) -> Dict[str, Any]:
    out = _deep_snake(dict(params))
    if "from" in out:
        out["from_email"] = out.pop("from")
    if "to" in out and isinstance(_one(out["to"]), str):
        out["to_email"] = _one(out.pop("to"))
    if "reply_to" in out:
        out["reply_to"] = _one(out["reply_to"])
    if isinstance(out.get("tags"), list):
        out["tags"] = {t["name"]: t["value"] for t in out["tags"]}
    if isinstance(out.get("attachments"), list):
        out["attachments"] = [_deep_snake(a) for a in out["attachments"]]
    return out
