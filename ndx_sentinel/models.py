"""Small common operation/result contract."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

FAILURE_STATUSES = frozenset(
    {
        "denied",
        "approval_required",
        "unsupported",
        "conflict",
        "failed",
        "unknown_outcome",
        "unavailable",
        "stale_authority",
    }
)


def canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class SentinelError(Exception):
    def __init__(self, status: str, message: str, *, code: str = ""):
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass
class Result:
    ok: bool = True
    target: str = "personal"
    operation: str = ""
    consequence: str = "C0"
    operation_id: str | None = None
    execution_id: str | None = None
    status: str = "completed"
    error_code: str | None = None
    revision: str = ""
    data: Any = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    truncated: bool = False

    def to_dict(self) -> dict:
        from .redaction import bounded

        return bounded(asdict(self))
