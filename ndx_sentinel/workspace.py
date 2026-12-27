"""Confined local workspace and fixed argument NDX Sentinel/Git process entry points."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
from pathlib import Path

from .models import SentinelError
from .profile import CredentialProvider, private
from .targets import Target, identifier


class Workspace:
    def __init__(self, target: Target, credentials=None):
        self.credentials = credentials or CredentialProvider()
        if not target.root or target.mode != "local":
            raise SentinelError(
                "unsupported", "Operation requires an operator-configured local root"
            )
        self.target = target
        self.root = Path(target.root).resolve()

    def personal_owned(self):
        marker = self.root / ".sentinel" / "personal.json"
        if not marker.is_file() or marker.is_symlink():
            return False
        value = json.loads(marker.read_text())
        return value == {
            "profile": "personal-v2",
            "target": self.target.alias,
            "root": str(self.root),
        }

    def path(self, relative: str) -> Path:
        parts = Path(relative).parts
        if (
            not parts
            or Path(relative).is_absolute()
            or ".." in parts
            or any(p.startswith(".") for p in parts)
            or "\\" in relative
            or "\x00" in relative
        ):
            raise SentinelError("denied", "Path is outside the authoring scope")
        path = self.root / relative
        if not path.resolve().is_relative_to(self.root) or path.is_symlink():
            raise SentinelError("denied", "Symlink escapes are not allowed")
        if not self.target.owns(parts[0]):
            raise SentinelError("denied", "Path must be inside an owned kit")
        return path

    def revision(self) -> str:
        value = hashlib.sha256(self.target.revision.encode())
        if self.root.exists():
            paths = [self.root / "sentinel.yaml", self.root / "events.yaml"]
            for kit in sorted(self.root.iterdir()):
                if kit.is_dir() and self.target.owns(kit.name):
                    paths.extend(sorted(p for p in kit.rglob("*") if p.is_file()))
            for path in paths:
                if path.exists():
                    if path.is_symlink() or not path.resolve().is_relative_to(self.root):
                        raise SentinelError("denied", "Source symlink is not permitted")
                    value.update(str(path.relative_to(self.root)).encode())
                    value.update(path.read_bytes())
        return value.hexdigest()

    def _run(self, argv: list[str], *, git=False) -> dict:
        if not self.root.is_dir():
            raise SentinelError("unavailable", "Initialize the configured workspace first")
        private = self.root / ".sentinel" / "process-home"
        private.mkdir(mode=0o700, parents=True, exist_ok=True)
        keys = {"PATH", "LANG", "TMPDIR", "TMP", "TEMP", "GOCACHE", "UV_CACHE_DIR"}
        if git:
            keys |= {
                "GIT_AUTHOR_NAME",
                "GIT_AUTHOR_EMAIL",
                "GIT_COMMITTER_NAME",
                "GIT_COMMITTER_EMAIL",
                "SSH_AUTH_SOCK",
                "GIT_CONFIG_COUNT",
            }
            keys |= {
                k for k in os.environ if k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
            }
        env = {k: v for k, v in os.environ.items() if k in keys}
        env.update(
            HOME=str(private),
            XDG_CACHE_HOME=str(private / "cache"),
            GIT_TERMINAL_PROMPT="0",
            GIT_PAGER="cat",
            NO_COLOR="1",
        )
        # Keep configured SSH signing material readable without inheriting application secrets.
        if git:
            env["HOME"] = os.environ.get("HOME", str(private))
        try:
            done = subprocess.run(
                argv,
                cwd=self.root,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SentinelError("unknown_outcome", "Process timed out; inspect workspace") from exc
        except OSError as exc:
            raise SentinelError("unavailable", "Configured executable unavailable") from exc
        if done.returncode:
            raise SentinelError(
                "failed", "Fixed command failed: " + (done.stdout + "\n" + done.stderr)[-8000:]
            )
        return {"stdout": done.stdout[-12000:], "returncode": done.returncode}

    def cli(self, action: str, *, kit: str = "", name: str = "") -> dict:
        if kit and not self.target.owns(kit):
            raise SentinelError("denied", "Kit is outside configured namespace")
        if name:
            identifier(name)
        commands = {
            "init": ["sre", "init", "--minimal", "--starter-kits=false", "--no-input", "--force"],
            "kit_new": ["sre", "kit", "new", kit, "--no-commit"],
            "flow_new": ["sre", "flow", "new", name, "--kit", kit, "--no-commit"],
            "validate": ["sre", "validate"],
            "test": ["sre", "test"],
            "audit": ["audit"],
            **{a: ["harness", a] for a in ("start", "stop", "status", "reload")},
        }
        if action not in commands:
            raise SentinelError("unsupported", "Unsupported CLI action")
        if action in {"start", "reload"} and not self.target.isolation_verified:
            raise SentinelError(
                "denied",
                "NDX Sentinel Server may bind all interfaces. Verify "
                "process/network isolation before starting or reloading",
            )
        args = [self.target.binary, *commands[action], "-p", str(self.root)]
        if action == "start":
            args.append("--daemon")
            binary_name = Path(self.target.binary).name
            companion = binary_name in {"snlite", "snlitedev"} or binary_name.startswith(
                ("snlite-", "snlitedev-")
            )
            if self.target.socket and not companion:
                raise SentinelError("unsupported", "Use NDX Sentinel Companion for Unix startup")
            if companion:
                if self.target.socket:
                    import stat

                    parent = Path(self.target.socket).parent
                    parent.mkdir(mode=0o700, exist_ok=True)
                    private(parent, 0o700, stat.S_ISDIR)
                    args.extend(["--socket", self.target.socket])
                else:
                    from urllib.parse import urlsplit

                    url = urlsplit(self.target.origin)
                    args.extend(["--socket=", "--host", url.hostname, "--port", str(url.port)])
        return self._run(args)

    def bootstrap(self):
        if not self.target.personal or self.root.exists():
            raise SentinelError("conflict", "Personal root must be new and explicitly configured")
        self.root.mkdir(parents=True, mode=0o700)
        self.cli("init")
        config_path = self.root / ".sentinel" / "config.json"
        config = json.loads(config_path.read_text())
        token = secrets.token_urlsafe(32)
        from urllib.parse import urlsplit

        config.setdefault("api", {}).update(
            debug_mode=False, tokens=[token], port=urlsplit(self.target.origin).port or 8080
        )
        config_path.write_text(json.dumps(config))
        config_path.chmod(0o600)
        if not self.target.credential_env:
            raise SentinelError("denied", "Personal target requires a dedicated credential_env")
        self.credentials.tokens[self.target.revision] = token
        import yaml

        project_path = self.root / "sentinel.yaml"
        project = yaml.safe_load(project_path.read_text()) or {}
        project["git"] = {"sync": "off", "push": False}
        project["hotreload"] = {"yaml": "safe"}
        project["limits"] = {
            "max_body_size": 1048576,
            "max_file_size": 1048576,
            "max_file_count": 4,
        }
        project_path.write_text(yaml.safe_dump(project))
        marker = self.root / ".sentinel" / "personal.json"
        marker.write_text(
            json.dumps(
                {"profile": "personal-v2", "target": self.target.alias, "root": str(self.root)}
            )
        )
        marker.chmod(0o600)
        self._run(["git", "init", "--quiet"], git=True)
        return {
            "initialized": True,
            "namespace": "agent.*",
            "started": False,
            "credential": "Stored in private NDX Sentinel config; never returned",
        }

    def git(self, action: str, *, paths=(), message=""):
        for path in paths:
            self.path(path)
        commands = {
            "status": ["status", "--short"],
            "diff": ["diff", "--no-ext-diff", "--no-textconv"],
            "log": ["log", "-10", "--oneline"],
            "add": ["add", "--", *paths],
            "commit": ["commit", "-S", "--only", "-m", message, "--", *paths],
        }
        if action not in commands or (action in {"add", "commit"} and not paths):
            raise SentinelError("denied", "Git writes require explicit confined paths")
        if action == "commit" and any(
            os.environ.get(k) != expected
            for k, expected in (
                ("GIT_AUTHOR_NAME", "NDX Agent"),
                ("GIT_COMMITTER_NAME", "NDX Agent"),
                ("GIT_AUTHOR_EMAIL", "agents@ndx.video"),
                ("GIT_COMMITTER_EMAIL", "agents@ndx.video"),
            )
        ):
            raise SentinelError("denied", "NDX Agent signing environment is required")
        return self._run(["git", "-c", "core.hooksPath=/dev/null", *commands[action]], git=True)
