"""Decisive live cross-harness Yin-Yang journey test for Antigravity + Companion + Hermes."""

from __future__ import annotations

import http.client
import importlib.util
import json
import os
import socket
import subprocess
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

import pytest

from ndx_sentinel.runtime import ProfileRuntime
from ndx_sentinel.targets import Target, TargetRegistry

REPO_ROOT = Path(__file__).resolve().parents[3]
_MCP_STDIO_SPEC = importlib.util.spec_from_file_location(
    "_ndx_sentinel_mcp_stdio",
    REPO_ROOT / "tests" / "conformance" / "mcp_stdio.py",
)
assert _MCP_STDIO_SPEC is not None and _MCP_STDIO_SPEC.loader is not None
_MCP_STDIO_MOD = importlib.util.module_from_spec(_MCP_STDIO_SPEC)
_MCP_STDIO_SPEC.loader.exec_module(_MCP_STDIO_MOD)
PROTOCOL_VERSION = _MCP_STDIO_MOD.PROTOCOL_VERSION
McpProtocolError = _MCP_STDIO_MOD.McpProtocolError
McpStdioClient = _MCP_STDIO_MOD.McpStdioClient

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("NDX_SENTINEL_LIVE") != "1",
        reason="live companion disabled",
    ),
]

ANTIGRAVITY_MCP_CONFIG = REPO_ROOT / "integrations" / "antigravity" / "mcp_config.json"

OPERATOR_PASSPHRASE_STR = "test-passphrase-123"
OPERATOR_PASSPHRASE = f"{OPERATOR_PASSPHRASE_STR}\n".encode("utf-8")
SYNTHETIC_SECRET_NAME = "crm_api_key"
SYNTHETIC_SECRET_VALUE = "secret-crm-value-999"


class _Host:
    delegated = False
    session_id = "owner"

    def session_source(self) -> str:
        return "cli"

    def in_delegated_child(self, **kwargs: Any) -> bool:
        return self.delegated


class _UnixHTTPConnection(http.client.HTTPConnection):
    """Minimal HTTP/1.1 client over a Unix domain socket."""

    def __init__(self, socket_path: str, timeout: float = 10.0) -> None:
        super().__init__("localhost", timeout=timeout)
        self._socket_path = socket_path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self._socket_path)
        self.sock = sock


def _unix_request(
    socket_path: str,
    method: str,
    path: str,
    token: str,
    body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    conn = _UnixHTTPConnection(socket_path)
    headers = {"Authorization": f"Bearer {token}"}
    payload: bytes | None = None
    if body is not None:
        payload = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    try:
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {"raw": raw}
        return resp.status, data
    finally:
        conn.close()


class _ConfiguredMcpStdioClient(McpStdioClient):
    """McpStdioClient that launches using exact argv substituted from mcp_config.json."""

    def __init__(
        self,
        argv: list[str],
        *,
        root: str | Path,
        socket_path: str | Path,
        token: str,
        token_env: str,
        timeout: float = 15.0,
    ) -> None:
        super().__init__(
            argv[0],
            root,
            socket_path,
            token,
            token_env=token_env,
            timeout=timeout,
        )
        self._argv = list(argv)

    def __enter__(self) -> _ConfiguredMcpStdioClient:
        env = dict(os.environ)
        env[self.token_env] = self.token
        self._proc = subprocess.Popen(
            self._argv,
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
                "clientInfo": {"name": "antigravity-journey", "version": "1.0.0"},
            },
        )
        if "error" in init:
            self.close()
            raise McpProtocolError(f"MCP initialize failed: {init['error']}")
        self.server_info = init.get("result", {})
        self.notify("notifications/initialized")
        return self


def launch_antigravity_mcp_from_config(
    config_path: Path,
    *,
    binary: str,
    sre_root: str | Path,
    socket_path: str | Path,
    token: str,
) -> McpStdioClient:
    """Parse real Antigravity mcp_config.json, verify zero-Python command, and spawn MCP."""
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    servers = raw.get("mcpServers", {})
    assert "ndx-sentinel" in servers, f"Missing ndx-sentinel in {config_path}"
    entry = servers["ndx-sentinel"]
    assert entry.get("command") == "snlite", (
        f"Antigravity mcp_config.json must invoke native 'snlite' directly, got {entry!r}"
    )

    raw_args = entry.get("args", [])
    assert isinstance(raw_args, list) and raw_args, f"Invalid args in {config_path}: {raw_args!r}"

    substituted: list[str] = []
    token_env = "SNLITE_MCP_TOKEN"
    i = 0
    while i < len(raw_args):
        arg = str(raw_args[i])
        if arg == "--socket" and i + 1 < len(raw_args):
            substituted.append(arg)
            substituted.append(str(socket_path))
            i += 2
            continue
        if arg == "--token-env" and i + 1 < len(raw_args):
            token_env = str(raw_args[i + 1])
            substituted.append(arg)
            substituted.append(token_env)
            i += 2
            continue
        substituted.append(arg.replace("/path/to/your-companion-sre", str(sre_root)))
        i += 1

    env_block = entry.get("env", {})
    assert token_env in env_block, f"Expected {token_env} in env block of {config_path}"

    return _ConfiguredMcpStdioClient(
        [binary, *substituted],
        root=sre_root,
        socket_path=socket_path,
        token=token,
        token_env=token_env,
    )


class LocalReviewUIClient:
    """Drives `snlitedev -p <root> review --ui` over real loopback HTTP."""

    def __init__(self, binary: str, sre_root: str | Path) -> None:
        self.binary = binary
        self.sre_root = str(sre_root)
        self._proc: subprocess.Popen[str] | None = None
        self.base_url = ""
        self.host = ""
        self.origin = ""
        self.cookie = ""
        self.csrf_token = ""

    def __enter__(self) -> LocalReviewUIClient:
        self._proc = subprocess.Popen(
            [self.binary, "-p", self.sre_root, "review", "--ui"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        assert self._proc.stdout is not None
        line = self._proc.stdout.readline().strip()
        if not line.startswith("http://127.0.0.1:"):
            stderr = self._proc.stderr.read() if self._proc.stderr else ""
            self.close()
            raise RuntimeError(f"Unexpected review --ui stdout: {line!r} (stderr={stderr!r})")
        self.base_url = line.rstrip("/")
        parsed = urllib.parse.urlparse(self.base_url)
        self.host = parsed.netloc
        self.origin = f"{parsed.scheme}://{parsed.netloc}"
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        proc = self._proc
        if proc is None:
            return
        self._proc = None
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], dict[str, Any]]:
        conn = http.client.HTTPConnection(self.host, timeout=15.0)
        req_headers: dict[str, str] = {}
        if headers:
            req_headers.update(headers)
        payload: bytes | None = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        try:
            conn.request(method, path, body=payload, headers=req_headers)
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.getheaders()}
            try:
                data = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                data = {"raw": raw}
            return resp.status, resp_headers, data
        finally:
            conn.close()

    def login(self, passphrase: str) -> dict[str, Any]:
        status, headers, data = self._request(
            "POST",
            "/ui/login",
            body={"passphrase": passphrase},
            headers={"Origin": self.origin},
        )
        assert status == 200, f"Review UI login failed ({status}): {data!r}"
        set_cookie = headers.get("set-cookie", "")
        assert "httponly" in set_cookie.lower(), f"Missing HttpOnly in Set-Cookie: {set_cookie!r}"
        assert "samesite=strict" in set_cookie.lower(), (
            f"Missing SameSite=Strict in Set-Cookie: {set_cookie!r}"
        )
        self.cookie = set_cookie.split(";", 1)[0].strip()
        self.csrf_token = str(data.get("csrf_token", ""))
        assert self.cookie and self.csrf_token, (set_cookie, data)
        return data

    def get_proposal(self, proposal_id: str) -> tuple[int, dict[str, Any]]:
        status, _, data = self._request(
            "GET",
            f"/ui/proposals/{urllib.parse.quote(proposal_id, safe='')}",
            headers={"Cookie": self.cookie},
        )
        return status, data

    def approve(
        self,
        proposal_id: str,
        *,
        intent_digest: str,
        passphrase: str,
        reason: str = "approved via local review ui",
        origin: str | None = None,
        csrf_token: str | None = None,
        include_csrf: bool = True,
    ) -> tuple[int, dict[str, Any]]:
        headers = {
            "Origin": origin if origin is not None else self.origin,
            "Cookie": self.cookie,
        }
        if include_csrf:
            headers["X-CSRF-Token"] = csrf_token if csrf_token is not None else self.csrf_token
        status, _, data = self._request(
            "POST",
            f"/ui/proposals/{urllib.parse.quote(proposal_id, safe='')}/approve",
            body={
                "intent_digest": intent_digest,
                "passphrase": passphrase,
                "reason": reason,
            },
            headers=headers,
        )
        return status, data


class JourneyCompanion:
    """Manages a hardened `snlitedev` instance with Antigravity and Hermes clients."""

    def __init__(self, binary: str, base_dir: Path) -> None:
        self.binary = binary
        self.base_dir = base_dir
        self.root = base_dir / "sre"
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.socket_path = base_dir / "companion.sock"
        self.proc: subprocess.Popen[bytes] | None = None
        self.antigravity_token = ""
        self.hermes_token = ""

    def cli(
        self, *args: str, stdin_bytes: bytes | None = None, check: bool = True
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [self.binary, "-p", str(self.root), *args],
            input=stdin_bytes,
            capture_output=True,
            check=check,
            timeout=20,
        )

    def bootstrap(self) -> None:
        self.cli("sre", "init", "--minimal", "--starter-kits=false", "--no-input", "--force")
        self.cli("operator", "init", "--operator", "owner", stdin_bytes=OPERATOR_PASSPHRASE)
        self.antigravity_token = self.client_add("antigravity-user", "antigravity")
        self.hermes_token = self.client_add("hermes-user", "hermes")

        state_dir = self.root / ".sentinel"
        cfg_path = state_dir / "config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg.setdefault("api", {})["hardened"] = True
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

        secrets_path = state_dir / "secrets.json"
        secrets_path.touch(mode=0o600)
        secrets_path.write_text(
            json.dumps({SYNTHETIC_SECRET_NAME: SYNTHETIC_SECRET_VALUE}),
            encoding="utf-8",
        )
        self.start()

    def start(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            return
        if self.socket_path.exists():
            self.socket_path.unlink()
        self.proc = subprocess.Popen(
            [
                self.binary,
                "-p",
                str(self.root),
                "harness",
                "start",
                "--socket",
                str(self.socket_path),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + 15.0
        last_err: Exception | None = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                stderr = self.proc.stderr.read().decode("utf-8", errors="replace")
                raise RuntimeError(
                    f"snlitedev exited early (rc={self.proc.returncode}): {stderr}"
                )
            if self.socket_path.exists():
                try:
                    status, _ = _unix_request(
                        str(self.socket_path),
                        "GET",
                        "/v2/health/ready",
                        self.antigravity_token,
                    )
                    if status == 200:
                        return
                except OSError as exc:
                    last_err = exc
            time.sleep(0.05)
        raise RuntimeError(f"Timed out waiting for Companion socket: {last_err}")

    def stop(self) -> None:
        proc = self.proc
        if proc is None:
            return
        self.proc = None
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
        if proc.stdout:
            proc.stdout.close()
        if proc.stderr:
            proc.stderr.close()

    def client_add(self, principal: str, harness: str) -> str:
        res = self.cli("client", "add", principal, "--harness", harness)
        lines = [line.strip() for line in res.stdout.decode("utf-8").splitlines() if line.strip()]
        assert lines, f"Expected bearer token on stdout, got: {res.stdout!r}"
        return lines[-1]

    def approve_cli(self, proposal_id: str, reason: str = "verified") -> None:
        self.cli("approve", proposal_id, "--reason", reason, stdin_bytes=OPERATOR_PASSPHRASE)

    def antigravity_mcp(self) -> McpStdioClient:
        return launch_antigravity_mcp_from_config(
            ANTIGRAVITY_MCP_CONFIG,
            binary=self.binary,
            sre_root=self.root,
            socket_path=self.socket_path,
            token=self.antigravity_token,
        )

    def hermes_runtime(self, monkeypatch: pytest.MonkeyPatch) -> ProfileRuntime:
        env_var = "SNLITE_HERMES_JOURNEY_TOKEN"
        monkeypatch.setenv(env_var, self.hermes_token)
        target = Target(
            "personal",
            root=str(self.root),
            transport={"type": "unix", "socket": str(self.socket_path)},
            personal=True,
            isolation_verified=True,
            binary=self.binary,
            credential_env=env_var,
            secret_refs=(SYNTHETIC_SECRET_NAME,),
        )
        return ProfileRuntime(
            TargetRegistry({"personal": target}),
            ctx=_Host(),
            state_dir=self.base_dir / "hermes-journal",
        )


def _require_binary() -> str:
    binary = os.environ.get("SENTINEL_BINARY", "").strip()
    if not binary:
        pytest.fail("NDX_SENTINEL_LIVE=1 requires SENTINEL_BINARY to be set")
    path = Path(binary)
    if not path.is_file() or not os.access(path, os.X_OK):
        pytest.fail(f"SENTINEL_BINARY is missing or not executable: {binary}")
    return binary


@pytest.fixture
def companion(tmp_path: Path) -> JourneyCompanion:
    binary = _require_binary()
    comp = JourneyCompanion(binary, tmp_path)
    comp.bootstrap()
    try:
        yield comp
    finally:
        comp.stop()


def _op_id(prefix: str = "op") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _extract_proposal_id(resp: dict[str, Any]) -> str:
    if isinstance(resp.get("data"), dict):
        pid = resp["data"].get("proposal_id")
        if pid:
            return str(pid)
        prop = resp["data"].get("proposal")
        if isinstance(prop, dict) and (prop.get("proposal_id") or prop.get("id")):
            return str(prop.get("proposal_id") or prop.get("id"))
    prop = resp.get("proposal")
    if isinstance(prop, dict) and (prop.get("proposal_id") or prop.get("id")):
        return str(prop.get("proposal_id") or prop.get("id"))
    if resp.get("proposal_id"):
        return str(resp["proposal_id"])
    raise AssertionError(f"Could not extract proposal_id from response: {resp!r}")


def _extract_status(resp: dict[str, Any]) -> str:
    if isinstance(resp.get("proposal"), dict) and resp["proposal"].get("status"):
        return str(resp["proposal"]["status"])
    if isinstance(resp.get("data"), dict) and resp["data"].get("status"):
        return str(resp["data"]["status"])
    return str(resp.get("status", ""))


# ---------------------------------------------------------------------------
# 1. Decisive live cross-harness Yin-Yang journey
# ---------------------------------------------------------------------------


def test_decisive_antigravity_companion_review_ui_hermes_yinyang_journey(
    companion: JourneyCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    lookup_lua_path = companion.root / "agent.crm" / "fl" / "lookup.lua"
    lookup_yaml_path = companion.root / "agent.crm" / "test" / "lookup.yaml"

    with (
        companion.antigravity_mcp() as mcp,
        LocalReviewUIClient(companion.binary, companion.root) as review_ui,
    ):
        # Step 1 (Antigravity MCP via mcp_config.json): capabilities + scaffold + propose CRM kit.
        caps = mcp.call_tool("sentinel_capabilities", {})
        assert caps.get("ok"), caps
        caps_blob = json.dumps(caps)
        assert "proposal.durable" in caps_blob
        assert "approval.native_review" in caps_blob
        assert "mcp.stdio" in caps_blob

        scaffold = mcp.call_tool(
            "sentinel_proposal_create",
            {"operation_id": _op_id("scaffold"), "operation": "kit.scaffold", "kit": "agent.crm"},
        )
        assert scaffold.get("ok"), scaffold
        scaffold_pid = _extract_proposal_id(scaffold)
        if _extract_status(scaffold) == "pending_review":
            companion.approve_cli(scaffold_pid, "approve scaffold")
        scaffold_applied = mcp.call_tool("sentinel_proposal_apply", {"id": scaffold_pid})
        assert scaffold_applied.get("ok"), scaffold_applied

        crm_prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("crm-create"),
                "operation": "source.create",
                "kit": "agent.crm",
                "files": [
                    {
                        "path": "fl/lookup.lua",
                        "absent": True,
                        "content": (
                            "return function(ctx)\n"
                            "  local _ = sn and sn.secret and sn.secret.ref"
                            " and sn.secret.ref('crm_api_key')\n"
                            "  return {customer = ctx.input.id or 42, status = 'active',"
                            " source = 'antigravity'}\n"
                            "end\n"
                        ),
                    },
                    {
                        "path": "test/lookup.yaml",
                        "absent": True,
                        "content": (
                            "steps:\n"
                            "- run: lookup\n"
                            "  input: {id: 7}\n"
                            "  expect:\n"
                            "    result: {customer: 7, status: active, source: antigravity}\n"
                        ),
                    },
                ],
            },
        )
        assert crm_prop.get("ok"), crm_prop
        assert _extract_status(crm_prop) == "pending_review", crm_prop
        crm_pid = _extract_proposal_id(crm_prop)
        assert not lookup_lua_path.exists(), "Unapproved proposal must not touch disk"

        # Step 2 (Companion Local Trusted Review UI): negative controls + login + inspect + approve.
        review_ui.login(OPERATOR_PASSPHRASE_STR)
        status, proposal_view = review_ui.get_proposal(crm_pid)
        assert status == 200, (status, proposal_view)
        diff_text = str(proposal_view.get("diff_text", ""))
        assert "fl/lookup.lua" in diff_text
        assert "test/lookup.yaml" in diff_text
        intent_digest = str(proposal_view.get("intent_digest", ""))
        assert intent_digest, proposal_view

        # Negative UI security checks: bad Origin -> 403, missing CSRF -> 403, bad digest -> 409.
        bad_origin_status, _ = review_ui.approve(
            crm_pid,
            intent_digest=intent_digest,
            passphrase=OPERATOR_PASSPHRASE_STR,
            origin="http://evil.example.test",
        )
        assert bad_origin_status == 403

        no_csrf_status, _ = review_ui.approve(
            crm_pid,
            intent_digest=intent_digest,
            passphrase=OPERATOR_PASSPHRASE_STR,
            include_csrf=False,
        )
        assert no_csrf_status == 403

        bad_digest_status, _ = review_ui.approve(
            crm_pid,
            intent_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
            passphrase=OPERATOR_PASSPHRASE_STR,
        )
        assert bad_digest_status == 409

        # Clean approval via Local Review UI.
        approve_status, approved_body = review_ui.approve(
            crm_pid,
            intent_digest=intent_digest,
            passphrase=OPERATOR_PASSPHRASE_STR,
            reason="reviewed in local trusted UI",
        )
        assert approve_status == 200, (approve_status, approved_body)

        # Approval != Dispatch: disk must still be untouched until client calls apply.
        assert not lookup_lua_path.exists(), "Approval alone must not write files to disk"

        # Step 3 (Antigravity Apply & Native Test): apply + validate + test + reload.
        applied = mcp.call_tool("sentinel_proposal_apply", {"id": crm_pid})
        assert applied.get("ok"), applied
        assert lookup_lua_path.is_file()
        assert lookup_yaml_path.is_file()

        validated = mcp.call_tool("sentinel_sre_validate", {})
        assert validated.get("ok"), validated

        tested = mcp.call_tool("sentinel_sre_test", {})
        assert tested.get("ok"), tested

        kit_list = mcp.call_tool("sentinel_kits_list", {})
        assert kit_list.get("ok") and "crm" in json.dumps(kit_list), kit_list

        # Step 4 (Hermes Inspect & Run): Hermes inspects Antigravity-authored kit and runs it.
        hermes = companion.hermes_runtime(monkeypatch)
        kits = hermes.handle("sentinel_kit", {"action": "list"})
        assert kits.get("ok") and any(
            k.get("namespace") == "agent" and k.get("kit_name") == "crm"
            for k in kits["data"].get("kits", [])
        ), kits

        src = hermes.handle(
            "sentinel_source", {"action": "get", "path": "agent.crm/fl/lookup.lua"}
        )
        assert src.get("ok") and "antigravity" in json.dumps(src), src

        flows = hermes.handle("sentinel_flow", {"action": "list"})
        assert flows.get("ok") and "lookup" in json.dumps(flows), flows

        flow_res = hermes.handle(
            "sentinel_flow",
            {"action": "run", "kit": "agent.crm", "name": "lookup", "input": {"id": 7}},
        )
        if flow_res.get("status") == "approval_required":
            f_pid = _extract_proposal_id(flow_res)
            f_status, f_view = review_ui.get_proposal(f_pid)
            assert f_status == 200, (f_status, f_view)
            f_app_status, _ = review_ui.approve(
                f_pid,
                intent_digest=str(f_view["intent_digest"]),
                passphrase=OPERATOR_PASSPHRASE_STR,
                reason="approve hermes flow run",
            )
            assert f_app_status == 200
            flow_res = hermes.handle(
                "sentinel_proposal", {"action": "apply", "proposal_id": f_pid}
            )
        assert flow_res.get("ok"), flow_res
        flow_blob = json.dumps(flow_res)
        assert "antigravity" in flow_blob and "active" in flow_blob, flow_res

        # Explicitly close Hermes runtime reference before exiting MCP context.
        del hermes

    # Step 5 (Standalone Survival after BOTH Harnesses Close):
    # Both `snlite mcp` and `ProfileRuntime` are closed; kit continues operating natively.
    native_validate = companion.cli("sre", "validate")
    assert native_validate.returncode == 0, native_validate.stderr.decode("utf-8", errors="replace")

    native_test = companion.cli("sre", "test")
    assert native_test.returncode == 0, native_test.stderr.decode("utf-8", errors="replace")

    health_status, health_body = _unix_request(
        str(companion.socket_path), "GET", "/v2/health/ready", companion.antigravity_token
    )
    assert health_status == 200, (health_status, health_body)


# ---------------------------------------------------------------------------
# 2. Antigravity negative security controls
# ---------------------------------------------------------------------------


def test_antigravity_negative_controls(
    companion: JourneyCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)

    with companion.antigravity_mcp() as mcp:
        # 1. Cannot self-approve: no approve/deny tools exposed; reserved args rejected.
        tools = {t["name"] for t in mcp.list_tools()}
        assert not any("approve" in name or "deny" in name for name in tools), tools

        reserved_rejected = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("bad-auth"),
                "operation": "kit.scaffold",
                "kit": "agent.forbidden",
                "approved": True,
                "operator": "owner",
            },
        )
        assert not reserved_rejected.get("ok"), reserved_rejected

        # Scaffold a kit for subsequent negative checks.
        scaffold = mcp.call_tool(
            "sentinel_proposal_create",
            {"operation_id": _op_id("neg-scaf"), "operation": "kit.scaffold", "kit": "agent.neg"},
        )
        assert scaffold.get("ok"), scaffold
        scaf_pid = _extract_proposal_id(scaffold)
        if _extract_status(scaffold) == "pending_review":
            companion.approve_cli(scaf_pid, "scaffold neg")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": scaf_pid}).get("ok")

        # Cannot apply an unapproved pending_review proposal.
        unapproved = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("unapproved"),
                "operation": "source.create",
                "kit": "agent.neg",
                "files": [
                    {
                        "path": "fl/unapproved.lua",
                        "absent": True,
                        "content": "return function(ctx) return {ok = true} end\n",
                    }
                ],
            },
        )
        assert unapproved.get("ok"), unapproved
        unapproved_pid = _extract_proposal_id(unapproved)
        apply_unapproved = mcp.call_tool("sentinel_proposal_apply", {"id": unapproved_pid})
        assert not apply_unapproved.get("ok"), apply_unapproved
        assert "APPROVAL_REQUIRED" in json.dumps(apply_unapproved).upper()

        # 2. Cannot bypass revision/ETag guards.
        init_file = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("etag-init"),
                "operation": "source.create",
                "kit": "agent.neg",
                "files": [
                    {
                        "path": "fl/guarded.lua",
                        "absent": True,
                        "content": "return function(ctx) return {v = 1} end\n",
                    }
                ],
            },
        )
        assert init_file.get("ok"), init_file
        init_pid = _extract_proposal_id(init_file)
        companion.approve_cli(init_pid, "init guarded")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": init_pid}).get("ok")

        read_v1 = mcp.call_tool(
            "sentinel_source_read", {"kit": "agent.neg", "path": "fl/guarded.lua"}
        )
        assert read_v1.get("ok"), read_v1
        etag_v1 = read_v1["etag"]

        stale_write = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("stale-write"),
                "operation": "source.write",
                "kit": "agent.neg",
                "files": [
                    {
                        "path": "fl/guarded.lua",
                        "expected_etag": etag_v1,
                        "content": "return function(ctx) return {v = 99} end\n",
                    }
                ],
            },
        )
        assert stale_write.get("ok"), stale_write
        stale_pid = _extract_proposal_id(stale_write)
        companion.approve_cli(stale_pid, "approve stale write")

        winner_write = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("winner-write"),
                "operation": "source.write",
                "kit": "agent.neg",
                "files": [
                    {
                        "path": "fl/guarded.lua",
                        "expected_etag": etag_v1,
                        "content": "return function(ctx) return {v = 2} end\n",
                    }
                ],
            },
        )
        assert winner_write.get("ok"), winner_write
        winner_pid = _extract_proposal_id(winner_write)
        companion.approve_cli(winner_pid, "approve winner write")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": winner_pid}).get("ok")

        stale_apply = mcp.call_tool("sentinel_proposal_apply", {"id": stale_pid})
        assert not stale_apply.get("ok"), stale_apply
        assert "CONFLICT" in json.dumps(stale_apply).upper()

        # 3. Cannot read raw secret values.
        secrets = mcp.call_tool("sentinel_secrets_list", {})
        assert secrets.get("ok"), secrets
        assert SYNTHETIC_SECRET_NAME in secrets.get("secrets", [])
        assert SYNTHETIC_SECRET_VALUE not in json.dumps(secrets)

        # 4. Strict cross-client isolation: cannot list, get, cancel, or apply Hermes's proposal.
        hermes_prop = hermes.handle(
            "sentinel_source",
            {
                "action": "create",
                "kit": "agent.neg",
                "name": "hermes_private",
                "text": "return function(ctx) return {owner = 'hermes'} end\n",
            },
        )
        assert hermes_prop.get("status") == "approval_required", hermes_prop
        hermes_pid = _extract_proposal_id(hermes_prop)

        mcp_list = mcp.call_tool("sentinel_proposal_list", {})
        assert hermes_pid not in json.dumps(mcp_list)
        assert not mcp.call_tool("sentinel_proposal_get", {"id": hermes_pid}).get("ok")
        assert not mcp.call_tool("sentinel_proposal_cancel", {"id": hermes_pid}).get("ok")
        assert not mcp.call_tool("sentinel_proposal_apply", {"id": hermes_pid}).get("ok")
