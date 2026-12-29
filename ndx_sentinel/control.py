"""Control v2 wire format, including Go encoding/json string and float rules."""

import base64
import hashlib
import hmac
import json
import os
from decimal import Decimal

from .models import SentinelError
from .profile import read_state

AUTHORING_CAPABILITY_KEYS = {
    "source.create": "authoring.source.create",
    "source.write": "authoring.source.write",
    "kit.scaffold": "authoring.kit.scaffold",
    "kit.reload": "authoring.kit.reload",
}

RESERVED_PROPOSAL_ARGS = frozenset(
    {
        "operator",
        "approval",
        "approved",
        "approval_id",
        "principal",
        "principal_id",
        "approver",
        "approval_channel",
    }
)


def _error(status: str, message: str, *, code: str | None = None) -> SentinelError:
    err = SentinelError(status, message)
    if code is not None:
        err.code = code
    return err


def _check_reserved_args(value) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if isinstance(k, str) and k.lower() in RESERVED_PROPOSAL_ARGS:
                raise _error(
                    "denied",
                    f"DENIED Reserved proposal argument key: {k}",
                    code="DENIED",
                )
            _check_reserved_args(v)
    elif isinstance(value, list):
        for item in value:
            _check_reserved_args(item)


def negotiate_mode(capabilities: dict, operation: str, consequence: str) -> str:
    if capabilities.get("proposal.durable") is True:
        if capabilities.get("proposal.apply") is not True:
            raise _error(
                "unsupported",
                "UNSUPPORTED Companion does not advertise proposal.apply.",
                code="UNSUPPORTED",
            )
        raw_hardened = capabilities.get("api.hardened")
        hardened = raw_hardened is not False and raw_hardened is not None
        native_review = capabilities.get("approval.native_review")
        legacy_evidence = capabilities.get("approval.legacy_evidence")
        if operation in AUTHORING_CAPABILITY_KEYS:
            cap_key = AUTHORING_CAPABILITY_KEYS[operation]
            if capabilities.get(cap_key) is not True:
                raise _error(
                    "unsupported",
                    f"UNSUPPORTED Companion does not advertise {cap_key}.",
                    code="UNSUPPORTED",
                )
            if not hardened and native_review is False and legacy_evidence is True:
                return "legacy"
            return "proposal"
        if operation == "flow.run":
            if consequence == "C3":
                if native_review is True:
                    return "proposal"
                if not hardened and legacy_evidence is True:
                    return "legacy_hmac"
                raise _error(
                    "unsupported",
                    "UNSUPPORTED Companion native review is not configured "
                    "and legacy approval evidence is disabled.",
                    code="UNSUPPORTED",
                )
            return "legacy_hmac"
        return "legacy"
    if consequence == "C3" and capabilities.get("approval.legacy_evidence") is False:
        raise _error(
            "unsupported",
            "UNSUPPORTED Companion disabled legacy approval evidence without durable proposals.",
            code="UNSUPPORTED",
        )
    return "legacy"


def proposal_request(
    operation_id,
    operation,
    kit,
    *,
    revision=None,
    files=None,
    args=None,
    flow=None,
    consequence=None,
) -> dict:
    if not operation_id:
        raise _error("denied", "A durable operation ID is required", code="DENIED")
    if args is not None:
        _check_reserved_args(args)
    data = {
        "operation_id": operation_id,
        "operation": operation,
        "kit": kit,
    }
    if revision:
        data["revision"] = revision
    if files:
        data["files"] = files
    if args:
        data["args"] = args
    if flow:
        data["flow"] = flow
    if consequence:
        data["class"] = consequence
    return data


def encode(value, *, ordered=False):
    if isinstance(value, dict):
        keys = value if ordered else sorted(value)
        return "{" + ",".join(encode(k) + ":" + encode(value[k]) for k in keys) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(encode, value)) + "]"
    if type(value) in (int, float):
        number = float(value)
        raw = json.dumps(number, allow_nan=False)
        if number == 0 or 1e-6 <= abs(number) < 1e21:
            return format(Decimal(raw), "f").removesuffix(".0")
        return raw.replace("e-0", "e-")
    raw = json.dumps(value, ensure_ascii=False)
    for ch in "<>&\u2028\u2029":
        raw = raw.replace(ch, "\\u%04x" % ord(ch))
    return raw


def operation(op_id, kit, flow, params, consequence, revision="", causation_id=""):
    if not op_id:
        raise SentinelError("denied", "A durable operation ID is required")
    data = dict(operation_id=op_id, kit=kit, flow=flow, input=params or {})
    if revision:
        data["revision"] = revision
    if causation_id:
        data["causation_id"] = causation_id
    data["class"] = consequence
    return data


def intent(identity, request):
    body = (
        "["
        + encode(identity["principal"])
        + ","
        + encode(identity["edition"])
        + ","
        + encode(request, ordered=True)
        + "]"
    )
    return hashlib.sha256(body.encode()).hexdigest()


def sign(target, row, approval):
    if target.approval_key_env:
        raw = os.environ.get(target.approval_key_env, "")
    elif target.mode == "local" and target.root:
        raw = read_state(target, "control.json")["key"]
    else:
        raw = ""
    key = base64.b64decode(raw, validate=True)
    if len(key) < 32:
        raise SentinelError("denied", "Configure the operator approval key")
    evidence = dict(
        approval_id=row["id"],
        operation_id=row["id"],
        intent_digest=row["intent_digest"],
        approver=approval["approver"],
        channel=approval["channel"],
        expires_unix=int(approval["expiry"]),
    )
    message = b"NDX-SENTINEL-CONTROL-V2\0" + encode(evidence, ordered=True).encode()
    evidence["signature"] = hmac.digest(key, message, "sha256").hex()
    return evidence
