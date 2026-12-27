"""Typed adapters; no model-supplied URLs or request methods."""

from dataclasses import dataclass
from typing import Any, Protocol

from ..models import SentinelError


@dataclass
class Response:
    status: int
    data: Any


def checked(response: Response) -> Any:
    data = response.data
    errors = {
        "UNSUPPORTED": ("unsupported", "Choose a supported capability."),
        "DENIED": ("denied", "Check your access and approval."),
        "STALE_AUTHORITY": ("stale_authority", "Refresh the target and review its revision."),
        "APPROVAL_REQUIRED": (
            "approval_required",
            "Ask an authorized operator to review this action.",
        ),
        "INTENT_CONFLICT": ("conflict", "The reviewed action changed. Start a new review."),
        "OUTCOME_UNCERTAIN": ("unknown_outcome", "Check the receipt before any retry."),
    }
    code = data.get("err") if isinstance(data, dict) else None
    if isinstance(code, str) and code in errors:
        status, message = errors[code]
        raise SentinelError(status, code + " " + message)
    if response.status == 409:
        raise SentinelError("conflict", "Sentinel reported a stale source revision")
    if response.status in {401, 403}:
        raise SentinelError("denied", "Sentinel rejected target credentials or scope")
    if response.status < 200 or response.status >= 300:
        raise SentinelError("failed", "Sentinel HTTP request failed")
    if isinstance(data, dict) and (
        data.get("ok") is False
        or data.get("err")
        or data.get("error")
        or str(data.get("status", "")).lower() in {"failed", "error", "denied"}
    ):
        raise SentinelError("failed", "Sentinel reported an operation failure")
    return data


class Transport(Protocol):
    def request(self, method: str, path: str, payload: dict | None = None) -> Response: ...
    def stream(self, path: str, *, limit: int = 100) -> list[dict]: ...
