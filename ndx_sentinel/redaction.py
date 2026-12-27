"""Defense in depth: secret masking and bounded, structured output."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

_SECRET_KEY_NAMES = frozenset(
    {
        "token",
        "secret",
        "password",
        "passwd",
        "api_key",
        "apikey",
        "authorization",
        "credential",
        "credentials",
        "private_key",
        "access_token",
        "refresh_token",
    }
)

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{6,}", re.I),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{10,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"CANARY_SECRET[A-Za-z0-9_-]*"),
)

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)ignore\s+(?:all\s+)?previous\s+instructions"),
    re.compile(r"(?i)<\|im_start\|>|<\|im_end\|>"),
    re.compile(r"(?i)<\s*script\b[^>]*>.*?<\s*/\s*script\s*>"),
)


def redact_string(text: str) -> str:
    """Mask secrets, prompt-injection markers, and active markup in a string."""
    cleaned = text
    for pattern in _SECRET_VALUE_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[UNTRUSTED_TEXT_REDACTED]", cleaned)
    return cleaned


def redact_value(value: Any, *, key_name: str | None = None) -> Any:
    """Recursively redact sensitive keys, secret tokens, and untrusted text."""
    if key_name is not None and key_name.lower() in _SECRET_KEY_NAMES:
        return "[REDACTED]"
    if isinstance(value, str):
        return redact_string(value)
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): redact_value(v, key_name=str(k)) for k, v in value.items()}
    return value


def project_fields(payload: dict[str, Any], allowed_fields: Iterable[str]) -> dict[str, Any]:
    """Project only allowlisted top-level fields and redact nested values."""
    allow = set(allowed_fields)
    projected: dict[str, Any] = {}
    for key, value in payload.items():
        if key in allow:
            projected[key] = redact_value(value, key_name=key)
    return projected


def contains_canary(value: Any) -> bool:
    """Return True if any secret or canary pattern survives serialization."""
    serialized = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    return any(pattern.search(serialized) for pattern in _SECRET_VALUE_PATTERNS)


def bounded(value: Any, *, secrets: Iterable[str] = (), limit: int = 24000) -> Any:
    """Keep envelopes valid; bound recursion, item counts and serialized output."""
    clipped = False
    secret_values = tuple(s for s in secrets if s)

    def walk(obj: Any, depth: int = 0, key: str = "") -> Any:
        nonlocal clipped
        if depth > 12:
            clipped = True
            return "[TRUNCATED]"
        if key.lower() in _SECRET_KEY_NAMES or re.search(
            r"(?:^|_)(?:token|secret|password|credential|private_key)(?:$|_)", key, re.I
        ):
            return "[REDACTED]"
        if isinstance(obj, dict):
            clipped |= len(obj) > 100
            return {str(k): walk(v, depth + 1, str(k)) for k, v in list(obj.items())[:100]}
        if isinstance(obj, (tuple, list)):
            clipped |= len(obj) > 100
            return [walk(v, depth + 1) for v in obj[:100]]
        if isinstance(obj, str):
            for secret in secret_values:
                obj = obj.replace(secret, "[REDACTED]")
            obj = redact_string(obj)
            obj = re.sub(
                r"(?i)(password|token|api_key|secret)\s*[=:]\s*[^\s,;]+", r"\1=[REDACTED]", obj
            )
            if len(obj) > 6000:
                clipped = True
                obj = obj[:6000] + "[TRUNCATED]"
            return obj
        return obj if obj is None or isinstance(obj, (int, float, bool)) else "[UNSUPPORTED]"

    result = walk(value)
    if len(json.dumps(result, ensure_ascii=True)) > limit:
        clipped = True
        if isinstance(result, dict) and "data" in result:
            result["data"] = "[TRUNCATED]"
            if len(json.dumps(result)) > limit:
                result = {"ok": False, "status": "failed", "data": "[TRUNCATED]"}
        else:
            result = "[TRUNCATED]"
    if isinstance(result, dict):
        result["truncated"] = bool(result.get("truncated")) or clipped
    return result
