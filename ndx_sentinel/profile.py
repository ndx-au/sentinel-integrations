"""Private operator state and profile-local service lifetimes."""

import json
import os
import stat
from pathlib import Path

from .models import SentinelError


def private(path, mode, kind):
    info = path.lstat()
    if not kind(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != mode:
        raise SentinelError("denied", "Unsafe NDX Sentinel private state permissions")


def read_state(target, name):
    directory = Path(target.root).resolve() / ".sentinel"
    private(directory, 0o700, stat.S_ISDIR)
    with os.fdopen(
        os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    ) as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise SentinelError("denied", "Private state requires an owned 0600 file")
        return json.load(source)


class CredentialProvider:
    def __init__(self):
        self.tokens = {}

    def token(self, target):
        if target.revision in self.tokens:
            return self.tokens[target.revision]
        if (
            target.personal
            and target.root
            and (Path(target.root) / ".sentinel/personal.json").exists()
        ):
            tokens = read_state(target, "config.json")["api"]["tokens"]
            if not tokens or not isinstance(tokens, list) or not isinstance(tokens[0], str):
                raise SentinelError("unavailable", "Missing personal credentials")
            self.tokens[target.revision] = tokens[0]
            return tokens[0]
        return os.environ.get(target.credential_env, "")


class ClientPool:
    def __init__(self, credentials):
        self.credentials = credentials
        self.clients = {}

    def __call__(self, target):
        from .client import Client

        if target.revision not in self.clients:
            self.clients[target.revision] = Client(target, credentials=self.credentials)
        return self.clients[target.revision]
