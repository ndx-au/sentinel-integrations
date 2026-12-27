"""Control v2 wire format, including Go encoding/json string and float rules."""

import base64
import hashlib
import hmac
import json
import os
from decimal import Decimal

from .models import SentinelError
from .profile import read_state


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
