"""HTTP over an operator-configured Unix socket for NDX Sentinel Companion."""

import http.client
import socket
import stat
from pathlib import Path

from ..profile import private
from .http import DirectHttpTransport


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str, *, authority="localhost", timeout=5):
        super().__init__(authority, timeout=timeout)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class UnixTransport(DirectHttpTransport):
    def connection(self):
        path = Path(self.target.socket)
        private(path.parent, 0o700, stat.S_ISDIR)
        private(path, 0o600, stat.S_ISSOCK)
        return UnixConnection(self.target.socket, timeout=self.timeout)
