"""Operator-owned targets. Tool arguments can select aliases only."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from .models import SentinelError, digest


def identifier(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
        raise SentinelError("denied", "Invalid identifier")
    return value


@dataclass(frozen=True)
class Target:
    alias: str
    mode: str = "local"
    environment: str = "development"
    origin: str = ""
    transport: dict | None = None
    approval_key_env: str = ""
    root: str = ""
    binary: str = "snlite"
    socket: str = ""
    credential_env: str = ""
    signing_key_env: str = ""
    ca_file: str = ""
    identity: str = ""
    namespaces: tuple[str, ...] = ("agent",)
    grants: tuple[str, ...] = ()
    personal: bool = False
    isolation_verified: bool = False
    rehearsal: bool = False
    policy_revision: str = "v2-1"
    secret_refs: tuple[str, ...] = ()
    mesh_name: str = ""

    def __post_init__(self):
        identifier(self.alias)
        if any(
            type(value) is not bool
            for value in (self.personal, self.isolation_verified, self.rehearsal)
        ):
            raise SentinelError("denied", "Target authority flags must be YAML booleans")
        if self.environment not in {"development", "lab", "production"}:
            raise SentinelError("denied", "Unknown environment")
        if self.mode not in {"local", "direct", "mesh"}:
            raise SentinelError("denied", "Unknown transport")
        if self.mode != "local" and self.transport is not None:
            raise SentinelError("denied", "Nested transport requires local mode")
        if self.mode == "local":
            spec = self.transport
            if spec is not None:
                if not isinstance(spec, dict) or self.origin or self.socket:
                    raise SentinelError("denied", "Ambiguous local transport")
                if (
                    spec.get("type") == "tcp"
                    and set(spec) == {"type", "endpoint"}
                    and spec["endpoint"]
                ):
                    object.__setattr__(self, "origin", spec["endpoint"])
                elif (
                    spec.get("type") == "unix"
                    and set(spec) == {"type", "socket"}
                    and spec["socket"]
                ):
                    object.__setattr__(self, "socket", spec["socket"])
                else:
                    raise SentinelError("denied", "Invalid local transport")
                object.__setattr__(self, "transport", None)
            if self.origin and self.socket:
                raise SentinelError("denied", "Choose one local transport")
            if not self.origin and not self.socket and self.root:
                object.__setattr__(self, "socket", str(Path(self.root) / ".sentinel/control.sock"))
        if self.mode == "direct" or (self.mode == "local" and self.origin):
            url = urlsplit(self.origin)
            if (
                url.username
                or url.password
                or url.path not in {"", "/"}
                or url.query
                or url.fragment
                or not url.hostname
            ):
                raise SentinelError(
                    "denied", "Target requires an origin without credentials or path"
                )
            if self.mode == "direct" and url.scheme != "https":
                raise SentinelError("denied", "Direct targets require verified HTTPS")
            if self.mode == "local":
                try:
                    loopback = ipaddress.ip_address(url.hostname).is_loopback
                except ValueError:
                    loopback = False
                if (
                    not loopback
                    or url.hostname not in {"127.0.0.1", "::1"}
                    or not url.port
                    or url.scheme != "http"
                ):
                    raise SentinelError(
                        "denied", "Local target requires a literal loopback address"
                    )
        if self.mode == "local" and self.socket and not Path(self.socket).is_absolute():
            raise SentinelError("denied", "Unix socket must be operator-configured and absolute")
        if self.mode == "mesh":
            if (
                not isinstance(self.socket, str)
                or not Path(self.socket).is_absolute()
                or "\0" in self.socket
            ):
                raise SentinelError("denied", "Mesh requires an absolute broker socket")
            if not self.identity and not self.mesh_name:
                raise SentinelError("denied", "Mesh requires a peer identity or name")
            if not isinstance(self.identity, str) or (
                self.identity and not re.fullmatch(r"ndi:[a-z0-9]{16,128}", self.identity)
            ):
                raise SentinelError("denied", "Invalid mesh identity")
            if not isinstance(self.mesh_name, str) or (
                self.mesh_name
                and (
                    len(self.mesh_name) > 253
                    or not re.fullmatch(
                        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ndx\.internal", self.mesh_name
                    )
                )
            ):
                raise SentinelError("denied", "Invalid mesh name")
        if self.personal and (self.environment != "development" or self.mode != "local"):
            raise SentinelError("denied", "Personal profile requires local development")
        if self.personal and self.namespaces != ("agent",):
            raise SentinelError("denied", "Personal profiles are confined to agent.*")

    @property
    def revision(self) -> str:
        return digest(asdict(self))

    def owns(self, kit: str) -> bool:
        return (
            isinstance(kit, str)
            and bool(re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*", kit))
            and kit.split(".")[0] in self.namespaces
        )


@dataclass
class TargetRegistry:
    targets: dict[str, Target] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> TargetRegistry:
        raw = yaml.safe_load(path.read_text()) or {}
        if set(raw) != {"targets"} or not isinstance(raw["targets"], dict):
            raise SentinelError("denied", "Expected operator targets mapping")
        targets = {}
        for alias, entry in raw["targets"].items():
            entry = dict(entry)
            for key in ("namespaces", "grants", "secret_refs"):
                if key in entry:
                    entry[key] = tuple(entry[key])
            targets[alias] = Target(alias=alias, **entry)
        return cls(targets)

    def get(self, alias: str) -> Target:
        if alias not in self.targets:
            raise SentinelError("denied", "Unknown target; ask the operator to configure its alias")
        return self.targets[alias]
