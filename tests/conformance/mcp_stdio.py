"""Zero-dependency JSON-RPC 2.0 stdio client for `snlitedev mcp`."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2025-03-26"
TOKEN_ENV = "SNLITE_MCP_TOKEN"


class McpProtocolError(RuntimeError):
    """Raised when `snlitedev mcp` emits invalid JSON-RPC or closes unexpectedly."""


class McpStdioClient:
    """Context manager driving `snlitedev -p <root> mcp` over newline-delimited JSON-RPC."""

    def __init__(
        self,
        binary: str,
        root: str | Path,
        socket_path: str | Path,
        token: str,
        *,
        token_env: str = TOKEN_ENV,
        timeout: float = 15.0,
    ) -> None:
        self.binary = binary
        self.root = str(root)
        self.socket_path = str(socket_path)
        self.token = token
        self.token_env = token_env
        self.timeout = timeout
        self._proc: subprocess.Popen[str] | None = None
        self._next_id = 1
        self._lock = threading.Lock()
        self.server_info: dict[str, Any] = {}

    def __enter__(self) -> McpStdioClient:
        env = dict(os.environ)
        env[self.token_env] = self.token
        self._proc = subprocess.Popen(
            [
                self.binary,
                "-p",
                self.root,
                "mcp",
                "--socket",
                self.socket_path,
                "--token-env",
                self.token_env,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
        )
        init = self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "ndx-conformance", "version": "1.0.0"},
            },
        )
        if "error" in init:
            self.close()
            raise McpProtocolError(f"MCP initialize failed: {init['error']}")
        self.server_info = init.get("result", {})
        self.notify("notifications/initialized")
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        proc = self._proc
        if proc is None:
            return
        self._proc = None
        try:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2.0)
        finally:
            if proc.stdout and not proc.stdout.closed:
                proc.stdout.close()
            if proc.stderr and not proc.stderr.closed:
                proc.stderr.close()

    def _send(self, message: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise McpProtocolError("MCP process is not running")
        line = json.dumps(message, separators=(",", ":"))
        self._proc.stdin.write(line + "\n")
        self._proc.stdin.flush()

    def _read_message(self) -> dict[str, Any]:
        if self._proc is None or self._proc.stdout is None:
            raise McpProtocolError("MCP process is not running")
        line = self._proc.stdout.readline()
        if line == "":
            stderr = ""
            if self._proc.stderr is not None:
                stderr = self._proc.stderr.read()
            raise McpProtocolError(
                f"MCP stdout closed unexpectedly (rc={self._proc.poll()}): {stderr.strip()}"
            )
        stripped = line.strip()
        if not stripped:
            raise McpProtocolError("MCP emitted blank line on stdout")
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise McpProtocolError(f"Non-JSON output on MCP stdout: {stripped!r}") from exc
        if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
            raise McpProtocolError(f"Invalid JSON-RPC 2.0 frame on MCP stdout: {payload!r}")
        return payload

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        with self._lock:
            self._send(msg)

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            req_id = self._next_id
            self._next_id += 1
            msg: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
            if params is not None:
                msg["params"] = params
            self._send(msg)
            while True:
                frame = self._read_message()
                if "id" not in frame:
                    # Server notification; already validated as JSON-RPC 2.0.
                    continue
                if frame["id"] == req_id:
                    return frame
                raise McpProtocolError(
                    f"Unexpected JSON-RPC response id {frame['id']!r}, expected {req_id!r}"
                )

    def list_tools(self) -> list[dict[str, Any]]:
        resp = self.request("tools/list", {})
        if "error" in resp:
            raise McpProtocolError(f"tools/list failed: {resp['error']}")
        result = resp.get("result", {})
        tools = result.get("tools", [])
        if not isinstance(tools, list):
            raise McpProtocolError(f"Unexpected tools/list payload: {result!r}")
        return tools

    def call_tool(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        resp = self.request(
            "tools/call",
            {"name": name, "arguments": arguments if arguments is not None else {}},
        )
        if "error" in resp:
            return {"ok": False, "is_error": True, "rpc_error": resp["error"]}
        result = resp.get("result", {})
        is_error = bool(result.get("isError", False))
        content = result.get("content", [])
        if not content:
            return {"ok": not is_error, "is_error": is_error, "raw": result}
        first = content[0]
        text = first.get("text", "") if isinstance(first, dict) else ""
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return {"ok": not is_error, "is_error": is_error, "text": text}
        if isinstance(parsed, dict):
            parsed.setdefault("is_error", is_error)
            return parsed
        return {"ok": not is_error, "is_error": is_error, "data": parsed}
