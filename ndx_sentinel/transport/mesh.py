"""One authenticated local broker exchange per connection. Never retry a call."""

import base64
import http.client
import json
import os
import re
import stat
from pathlib import Path
from urllib.parse import urlencode

from ..models import SentinelError
from . import Response
from .unix import UnixConnection

MAX_REPLY = 4 << 20
READS = {"health-read": "health", "inventory-read": "inventory", "flow-list": "flows"}
WRITES = {"flow-invoke": ("invoke", "invocations"), "event-publish": ("publish", "events")}
DENIALS = {
    "DENIED",
    "REVOKED",
    "EXPIRED",
    "ROLLBACK",
    "EQUIVOCATION",
    "TRUST",
    "POLICY",
    "SCOPE",
    "SIGNATURE",
}


def verify_broker_socket(path: str):
    if (
        not isinstance(path, str)
        or not os.path.isabs(path)
        or not Path(path).name
        or ".." in Path(path).parts
    ):
        raise SentinelError("denied", "Invalid broker socket path")
    uid = os.geteuid()
    try:
        for parent in reversed(Path(path).parents):
            directory = os.lstat(parent)
            if not stat.S_ISDIR(directory.st_mode):
                raise SentinelError("denied", "Untrusted broker path")
        if directory.st_mode & 0o022 or directory.st_uid not in {0, uid}:
            raise SentinelError("denied", "Untrusted broker directory")
        sock = os.lstat(path)
    except FileNotFoundError:
        raise SentinelError("unavailable", "Broker socket missing") from None
    except (OSError, ValueError):
        raise SentinelError("denied", "Cannot verify broker socket") from None
    if not stat.S_ISSOCK(sock.st_mode) or stat.S_IMODE(sock.st_mode) != 0o600 or sock.st_uid != uid:
        raise SentinelError("denied", "Untrusted broker socket")


def rejection(raw):
    code = raw.strip().decode("ascii", errors="replace")
    if code in DENIALS:
        return SentinelError("denied", f"NDX-IP broker rejected call ({code})")
    if code == "REPLAY":
        return SentinelError("conflict", f"NDX-IP broker rejected replay ({code})")
    return SentinelError("unavailable", "NDX-IP broker unavailable")


def response_error(ambiguous, message):
    if ambiguous:
        return SentinelError(
            "unknown_outcome", "NDX-IP mesh mutation outcome unknown; reconcile before retrying"
        )
    return SentinelError("unavailable", message)


class MeshTransport:
    def __init__(self, target, timeout=35):
        self.target = target
        self.timeout = timeout

    def _exchange(self, route, body=None, nonce=None, *, ambiguous_on_post_connect=False):
        verify_broker_socket(self.target.socket)
        conn = UnixConnection(self.target.socket, authority="broker", timeout=self.timeout)
        try:
            conn.connect()
        except OSError:
            conn.close()
            raise SentinelError("unavailable", "NDX-IP broker connection unavailable") from None
        try:
            path = "/broker/v1/" + route
            if body is None:
                conn.request("GET", path)
            else:
                conn.request(
                    "POST",
                    path,
                    json.dumps(body, allow_nan=False).encode(),
                    {"Content-Type": "application/json", "Ndx-Request-Id": nonce},
                )
            with conn.getresponse() as response:
                raw = response.read(MAX_REPLY + 1)
                if response.status != 200:
                    raise rejection(raw)
                if len(raw) > MAX_REPLY or response.length:
                    raise ValueError
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError
                return data, response.getheader("Ndx-Request-Id", "")
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            raise response_error(
                ambiguous_on_post_connect, "Invalid or unavailable NDX-IP broker response"
            ) from None
        finally:
            conn.close()

    def summary(self):
        data, nonce = self._exchange("identity")
        if not re.fullmatch(r"[^,\s\x00-\x1f\x7f]+", nonce):
            raise SentinelError("unavailable", "Invalid broker nonce")
        return data, nonce

    def resolve(self, name):
        return self._exchange("resolve?" + urlencode({"name": name}))[0]

    def call(
        self,
        service_name,
        *,
        action="read",
        consequence=1,
        method="GET",
        path,
        payload=None,
        operation_id="",
    ):
        verify_broker_socket(self.target.socket)
        if type(consequence) is not int:
            raise SentinelError("denied", "Invalid mesh consequence")
        body = dict(
            service_name=service_name,
            action=action,
            consequence=consequence,
            method=method,
            path=path,
        )
        if service_name in WRITES:
            verb, route = WRITES[service_name]
            if (
                (action, consequence, method, path) != (verb, 2, "POST", "/ops/v1/" + route)
                or not isinstance(operation_id, str)
                or not operation_id.strip()
                or not isinstance(payload, dict)
                or payload.get("operation_id" if verb == "invoke" else "causation_id")
                != operation_id
            ):
                raise SentinelError("denied", "Invalid mesh mutation")
            body.update(
                operation_id=operation_id,
                content_type="application/json",
                body=base64.b64encode(json.dumps(payload, allow_nan=False).encode()).decode(),
            )
        else:
            valid = (service_name in READS and path == "/ops/v1/" + READS[service_name]) or (
                service_name == "execution-read"
                and re.fullmatch(r"/ops/v1/executions/[a-zA-Z0-9_-]{1,128}", path)
            )
            if (
                not valid
                or (action, consequence, method) != ("read", 1, "GET")
                or payload is not None
                or operation_id
            ):
                raise SentinelError("denied", "Invalid mesh read")
        peer = self.target.identity
        if peer and self.target.mesh_name:
            resolved = self.resolve(self.target.mesh_name)
            if resolved.get("device_id") != peer:
                raise SentinelError("denied", "Resolved mesh device identity mismatch")
            if resolved.get("stale"):
                raise SentinelError("unavailable", "Stale mesh resolution")
        if peer:
            body["target_device_id"] = peer
        else:
            body["name"] = self.target.mesh_name
        _, nonce = self.summary()
        mutation = consequence == 2
        reply, _ = self._exchange("call", body, nonce, ambiguous_on_post_connect=mutation)
        status = reply.get("status")
        try:
            if type(status) is not int or not 100 <= status <= 599:
                raise ValueError
            encoded = reply["body"]
            raw = base64.b64decode(encoded, validate=True) if encoded is not None else b""
            try:
                data = json.loads(raw) if raw else {}
            except ValueError:
                if 200 <= status < 300:
                    raise
                text = raw.decode("utf-8", errors="replace").strip()
                data = {"error": text} if text else {}
            return Response(status, data)
        except (ValueError, KeyError, TypeError, RecursionError):
            raise response_error(mutation, "Malformed mesh response") from None

    def request(self, method, path, payload=None):
        raise SentinelError(
            "unsupported",
            "Direct HTTP paths are not supported on NDX-IP mesh targets; use mesh operations",
        )

    def stream(self, path, *, limit=100):
        return self.request("GET", path)
