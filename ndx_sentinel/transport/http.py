"""stdlib HTTP, verified TLS, bounded SSE and Sentinel v2 signing interoperability."""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import secrets
import socket
import ssl
import time
from urllib.parse import urlsplit

from ..models import SentinelError
from ..profile import CredentialProvider
from ..targets import Target
from . import Response

MAX_BODY = 1 << 20


class DirectHttpTransport:
    def __init__(self, target: Target, *, timeout: float = 5, credentials=None):
        self.credentials = credentials or CredentialProvider()
        self.target = target
        self.url = urlsplit(target.origin)
        self.timeout = timeout

    def connection(self):
        if self.url.scheme == "https":
            context = ssl.create_default_context(cafile=self.target.ca_file or None)
            return http.client.HTTPSConnection(
                self.url.hostname, self.url.port, timeout=self.timeout, context=context
            )
        if self.target.mode != "local":
            raise SentinelError("denied", "HTTP is restricted to configured loopback targets")
        if not self.url.hostname:
            raise SentinelError("denied", "Configure a local socket or explicit TCP endpoint")
        return http.client.HTTPConnection(self.url.hostname, self.url.port, timeout=self.timeout)

    def headers(self, method: str, path: str, body: bytes) -> dict:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.target.credential_env:
            token = self.credentials.token(self.target)
            if not token:
                raise SentinelError("unavailable", "Configured target credential is unavailable")
            headers["Authorization"] = "Bearer " + token
        if self.target.signing_key_env:
            try:
                from cryptography.hazmat.primitives import serialization
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

                raw = base64.b64decode(os.environ[self.target.signing_key_env], validate=True)
                if len(raw) not in {32, 64}:
                    raise ValueError("Ed25519 key must be a 32-byte seed or 64-byte Sentinel key")
                key = Ed25519PrivateKey.from_private_bytes(raw[:32])
                pub = key.public_key().public_bytes(
                    serialization.Encoding.Raw, serialization.PublicFormat.Raw
                )
                fingerprint = base64.b64encode(hashlib.sha256(pub).digest()).decode()
                nonce = base64.urlsafe_b64encode(secrets.token_bytes(16)).decode().rstrip("=")
                timestamp = str(time.time_ns())
                body_digest = hashlib.sha256(body).hexdigest()
                components = [
                    "sentinel-request-v2",
                    fingerprint,
                    nonce,
                    timestamp,
                    method,
                    self.url.netloc.lower(),
                    path,
                    "application/json",
                    "",
                    "",
                    "",
                    body_digest,
                ]
                # Match Go encoding/json's HTML escaping in the signed protocol.
                message = json.dumps(components, ensure_ascii=False, separators=(",", ":"))
                for char, escaped in (
                    ("&", "\\u0026"),
                    ("<", "\\u003c"),
                    (">", "\\u003e"),
                    ("\u2028", "\\u2028"),
                    ("\u2029", "\\u2029"),
                ):
                    message = message.replace(char, escaped)
                sig = base64.b64encode(key.sign(message.encode())).decode()
                headers["X-Sn-Time"] = timestamp
                headers["X-Sn-Sig"] = f"v2:{fingerprint}:{nonce}:{body_digest}:{sig}"
            except (ImportError, KeyError, ValueError) as exc:
                raise SentinelError(
                    "unavailable", "Ed25519 signing credential unavailable"
                ) from exc
        return headers

    def _open(self, method: str, path: str, payload: dict | None = None, *, operation_id=None):
        if (
            not path.startswith("/")
            or path.startswith("//")
            or any(ch in path for ch in "\r\n\x00#")
        ):
            raise SentinelError("denied", "Invalid transport path")
        if (
            method == "PUT"
            and path.startswith("/src/")
            and (not payload or not payload.get("etag"))
        ):
            raise SentinelError("conflict", "Source writes require an explicit ETag")
        body = json.dumps(payload, separators=(",", ":")).encode() if payload is not None else b""
        if len(body) > MAX_BODY:
            raise SentinelError("denied", "Request exceeds size limit")
        headers = self.headers(method, path, body)
        if method != "GET":
            op = operation_id or (payload or {}).get("operation_id")
            if not op:
                raise SentinelError("denied", "Mutation requires an operation ID")
            headers["X-Operation-ID"] = op
        conn = self.connection()
        try:
            conn.connect()  # Connection failure cannot have dispatched a request.
        except OSError as exc:
            conn.close()
            raise SentinelError("unavailable", "Target connection unavailable") from exc
        try:
            conn.request(method, path, body=body, headers=headers)
            return conn, conn.getresponse()
        except (OSError, http.client.HTTPException) as exc:
            conn.close()
            status = "unavailable" if method == "GET" else "unknown_outcome"
            raise SentinelError(status, "Response lost; inspect journal before retrying") from exc

    def request(
        self, method: str, path: str, payload: dict | None = None, *, operation_id=None
    ) -> Response:
        conn, response = self._open(method, path, payload, operation_id=operation_id)
        try:
            body = response.read(MAX_BODY + 1)
            if len(body) > MAX_BODY:
                raise ValueError("oversized response")
            return Response(response.status, json.loads(body))
        except (ValueError, OSError, http.client.HTTPException) as exc:
            status = "failed" if method == "GET" else "unknown_outcome"
            raise SentinelError(status, "Invalid or incomplete Sentinel JSON response") from exc
        finally:
            conn.close()

    def stream(self, path: str, *, limit: int = 100) -> list[dict]:
        conn, response = self._open("GET", path)
        events = []
        consumed = 0
        deadline = time.monotonic() + self.timeout
        try:
            if response.status != 200:
                raise SentinelError("failed", "Execution log stream unavailable")
            if not response.getheader("Content-Type", "").startswith("text/event-stream"):
                raise SentinelError("failed", "Sentinel did not return an SSE log stream")
            while len(events) < min(limit, 100) and consumed < MAX_BODY:
                if time.monotonic() >= deadline:
                    break
                try:
                    line = response.readline(8193)
                except (socket.timeout, TimeoutError):
                    break
                if not line:
                    break
                consumed += len(line)
                if len(line) > 8192:
                    break
                if line.startswith(b"data:"):
                    try:
                        events.append(json.loads(line[5:]))
                    except ValueError:
                        events.append({"message": line[5:].decode(errors="replace").strip()})
            return events
        finally:
            conn.close()


class LocalHttpTransport(DirectHttpTransport):
    def __init__(self, target: Target, **kwargs):
        if target.mode != "local":
            raise SentinelError("denied", "Local transport requires loopback target")
        super().__init__(target, **kwargs)
