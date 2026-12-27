"""Cross-harness conformance suite for Hermes and native `snlite mcp`."""

from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from ndx_sentinel.commands import command
from ndx_sentinel.runtime import ProfileRuntime
from ndx_sentinel.targets import Target, TargetRegistry
from tests.conformance.mcp_stdio import McpStdioClient

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("NDX_SENTINEL_LIVE") != "1",
        reason="requires live hardened Companion (NDX_SENTINEL_LIVE=1)",
    ),
]

OPERATOR_PASSPHRASE = b"test-passphrase-123\n"
SYNTHETIC_SECRET_NAME = "crm_token"
SYNTHETIC_SECRET_VALUE = "super-secret-value-999"

EXPECTED_MCP_TOOLS = frozenset(
    {
        "sentinel_kits_list",
        "sentinel_flows_list",
        "sentinel_proposal_list",
        "sentinel_capabilities",
        "sentinel_source_read",
        "sentinel_secrets_list",
        "sentinel_proposal_create",
        "sentinel_proposal_get",
        "sentinel_proposal_apply",
        "sentinel_proposal_cancel",
        "sentinel_operation_get",
        "sentinel_execution_logs",
        "sentinel_flow_run",
        "sentinel_executions_list",
        "sentinel_sre_validate",
        "sentinel_sre_test",
    }
)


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


class HardenedCompanion:
    """Manages a disposable hardened `snlitedev` instance for conformance tests."""

    def __init__(self, binary: str, base_dir: Path) -> None:
        self.binary = binary
        self.base_dir = base_dir
        self.root = base_dir / "sre"
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.socket_path = base_dir / "companion.sock"
        self.proc: subprocess.Popen[bytes] | None = None
        self.hermes_token = ""
        self.mcp_token = ""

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
        self.hermes_token = self.client_add("hermes-client", "hermes")
        self.mcp_token = self.client_add("mcp-client", "mcp")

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
                        str(self.socket_path), "GET", "/v2/health/ready", self.mcp_token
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

    def restart(self) -> None:
        self.stop()
        self.start()

    def client_add(self, principal: str, harness: str) -> str:
        res = self.cli("client", "add", principal, "--harness", harness)
        lines = [line.strip() for line in res.stdout.decode("utf-8").splitlines() if line.strip()]
        assert lines, f"Expected bearer token on stdout, got: {res.stdout!r}"
        return lines[-1]

    def client_list(self) -> list[dict[str, str]]:
        res = self.cli("client", "list")
        clients: list[dict[str, str]] = []
        for line in res.stdout.decode("utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            clients.append(
                {
                    "credential_id": parts[0].strip(),
                    "principal_id": parts[1].strip().strip('"') if len(parts) > 1 else "",
                    "harness": parts[2].strip().strip('"') if len(parts) > 2 else "",
                    "revoked": parts[3].strip() if len(parts) > 3 else "",
                }
            )
        return clients

    def client_revoke(self, credential_id: str) -> None:
        self.cli("client", "revoke", credential_id)

    def approve(self, proposal_id: str, reason: str = "verified") -> None:
        self.cli("approve", proposal_id, "--reason", reason, stdin_bytes=OPERATOR_PASSPHRASE)

    def deny(self, proposal_id: str, reason: str = "rejected") -> None:
        self.cli("deny", proposal_id, "--reason", reason, stdin_bytes=OPERATOR_PASSPHRASE)

    def mcp_client(self, token: str | None = None) -> McpStdioClient:
        return McpStdioClient(
            self.binary,
            self.root,
            self.socket_path,
            token if token is not None else self.mcp_token,
        )

    def hermes_runtime(
        self,
        monkeypatch: pytest.MonkeyPatch,
        *,
        token: str | None = None,
        state_name: str = "hermes-journal",
        env_var: str = "SNLITE_HERMES_CONFORMANCE_TOKEN",
    ) -> ProfileRuntime:
        monkeypatch.setenv(env_var, token if token is not None else self.hermes_token)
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
            state_dir=self.base_dir / state_name,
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
def companion(tmp_path: Path) -> HardenedCompanion:
    binary = _require_binary()
    comp = HardenedCompanion(binary, tmp_path)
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


def _mcp_scaffold_and_approve(companion: HardenedCompanion, mcp: McpStdioClient, kit: str) -> None:
    prop = mcp.call_tool(
        "sentinel_proposal_create",
        {"operation_id": _op_id("scaffold"), "operation": "kit.scaffold", "kit": kit},
    )
    assert prop.get("ok"), prop
    pid = _extract_proposal_id(prop)
    companion.approve(pid, "scaffold kit")
    applied = mcp.call_tool("sentinel_proposal_apply", {"id": pid})
    assert applied.get("ok"), applied


# ---------------------------------------------------------------------------
# 1. Unknown actions & closed schemas
# ---------------------------------------------------------------------------


def test_unknown_actions_and_closed_schemas(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)

    # Hermes rejects unknown action and reserved authority keys.
    bad_action = hermes.handle("sentinel_proposal", {"action": "approve", "proposal_id": "p1"})
    assert not bad_action["ok"]

    bad_authority = hermes.handle(
        "sentinel_kit",
        {"action": "scaffold", "kit": "agent.bad", "approved": True, "operator": "owner"},
    )
    assert not bad_authority["ok"]

    with companion.mcp_client() as mcp:
        unknown_tool = mcp.call_tool("sentinel_unknown_tool", {})
        assert not unknown_tool["ok"]

        bad_mcp = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("bad"),
                "operation": "kit.scaffold",
                "kit": "agent.bad",
                "approved": True,
                "operator": "owner",
            },
        )
        assert not bad_mcp["ok"]


# ---------------------------------------------------------------------------
# 2. Unverified / revoked requesters
# ---------------------------------------------------------------------------


def test_revoked_requester_fails_closed(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    temp_token = companion.client_add("temp-client", "mcp")
    clients = companion.client_list()
    temp_entries = [c for c in clients if c["principal_id"] == "temp-client"]
    assert temp_entries, f"temp-client not found in {clients!r}"
    cred_id = temp_entries[-1]["credential_id"]

    # Confirm the new client works in both Hermes and snlite mcp before revocation.
    hermes_temp = companion.hermes_runtime(
        monkeypatch,
        token=temp_token,
        state_name="temp-journal",
        env_var="SNLITE_TEMP_CONFORMANCE_TOKEN",
    )
    assert hermes_temp.handle("sentinel_target", {"action": "capabilities"})["ok"]

    with companion.mcp_client(token=temp_token) as mcp_temp:
        assert mcp_temp.call_tool("sentinel_capabilities", {})["ok"]

    # Revoke and confirm immediate fail-closed behavior on both harnesses.
    companion.client_revoke(cred_id)

    revoked_hermes = hermes_temp.handle("sentinel_target", {"action": "capabilities"})
    assert not revoked_hermes["ok"]

    with companion.mcp_client(token=temp_token) as mcp_revoked:
        revoked_mcp = mcp_revoked.call_tool("sentinel_capabilities", {})
        assert not revoked_mcp["ok"]


# ---------------------------------------------------------------------------
# 3. C3 self-approval rejection & hardened closure
# ---------------------------------------------------------------------------


def test_c3_self_approval_rejection_and_hardened_closure(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)

    with companion.mcp_client() as mcp:
        tools = {t["name"] for t in mcp.list_tools()}
        assert tools == EXPECTED_MCP_TOOLS
        assert not any("approve" in name or "deny" in name for name in tools)
        _mcp_scaffold_and_approve(companion, mcp, "agent.c3")

    # Hermes creates a Companion-native proposal; /sentinel-approve must refuse.
    plan = hermes.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.c3",
            "name": "selfcheck",
            "text": "return function(ctx) return {ok = true} end\n",
        },
    )
    assert plan["status"] == "approval_required", plan
    op_id = plan["operation_id"]

    approve_cmd = command(hermes, "sentinel-approve")
    refused = json.loads(approve_cmd(op_id, session_key="owner", platform="cli"))
    assert not refused["ok"]
    assert refused.get("status") == "denied"

    # Direct HTTP mutations fail closed with APPROVAL_REQUIRED in hardened mode.
    put_status, put_body = _unix_request(
        str(companion.socket_path),
        "PUT",
        "/src/agent.c3/fl/bypass.lua",
        companion.mcp_token,
        {"content": "return function(ctx) return {} end\n"},
    )
    assert put_status in (403, 409, 428) or put_body.get("err") == "APPROVAL_REQUIRED"
    assert put_body.get("err") == "APPROVAL_REQUIRED", put_body

    rl_status, rl_body = _unix_request(
        str(companion.socket_path),
        "POST",
        "/hl/kt/agent/c3/rl",
        companion.mcp_token,
        {},
    )
    assert rl_status in (403, 409, 428) or rl_body.get("err") == "APPROVAL_REQUIRED"
    assert rl_body.get("err") == "APPROVAL_REQUIRED", rl_body


# ---------------------------------------------------------------------------
# 4. Intent & revision/ETag invalidation
# ---------------------------------------------------------------------------


def test_intent_and_etag_invalidation(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)

    with companion.mcp_client() as mcp:
        _mcp_scaffold_and_approve(companion, mcp, "agent.etag")

        # Create initial file via MCP.
        init_prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("etag-init"),
                "operation": "source.create",
                "kit": "agent.etag",
                "files": [
                    {
                        "path": "fl/target.lua",
                        "absent": True,
                        "content": "return function(ctx) return {v = 1} end\n",
                    }
                ],
            },
        )
        assert init_prop["ok"], init_prop
        init_pid = _extract_proposal_id(init_prop)
        companion.approve(init_pid, "create target")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": init_pid})["ok"]

        read_v1 = mcp.call_tool(
            "sentinel_source_read", {"kit": "agent.etag", "path": "fl/target.lua"}
        )
        assert read_v1["ok"], read_v1
        etag_v1 = read_v1["etag"]

        # Propose stale write via MCP AND via Hermes against etag_v1.
        mcp_stale = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("mcp-stale"),
                "operation": "source.write",
                "kit": "agent.etag",
                "files": [
                    {
                        "path": "fl/target.lua",
                        "expected_etag": etag_v1,
                        "content": "return function(ctx) return {v = 99} end\n",
                    }
                ],
            },
        )
        assert mcp_stale["ok"], mcp_stale
        mcp_stale_pid = _extract_proposal_id(mcp_stale)
        companion.approve(mcp_stale_pid, "approve stale mcp write")

        hermes_stale = hermes.handle(
            "sentinel_source",
            {
                "action": "write",
                "path": "agent.etag/fl/target.lua",
                "etag": etag_v1,
                "text": "return function(ctx) return {v = 88} end\n",
            },
        )
        assert hermes_stale["status"] == "approval_required", hermes_stale
        hermes_stale_pid = _extract_proposal_id(hermes_stale)
        companion.approve(hermes_stale_pid, "approve stale hermes write")

        # Advance the file to v2 so etag_v1 is now stale.
        mcp_winner = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("mcp-winner"),
                "operation": "source.write",
                "kit": "agent.etag",
                "files": [
                    {
                        "path": "fl/target.lua",
                        "expected_etag": etag_v1,
                        "content": "return function(ctx) return {v = 2} end\n",
                    }
                ],
            },
        )
        assert mcp_winner["ok"], mcp_winner
        winner_pid = _extract_proposal_id(mcp_winner)
        companion.approve(winner_pid, "approve winner write")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": winner_pid})["ok"]

        # Both stale proposals must now fail closed with SOURCE.CONFLICT / conflict.
        mcp_conflict = mcp.call_tool("sentinel_proposal_apply", {"id": mcp_stale_pid})
        assert not mcp_conflict["ok"]
        assert "CONFLICT" in json.dumps(mcp_conflict).upper()

        hermes_conflict = hermes.handle(
            "sentinel_proposal", {"action": "apply", "proposal_id": hermes_stale_pid}
        )
        assert not hermes_conflict["ok"]
        assert "CONFLICT" in json.dumps(hermes_conflict).upper()


# ---------------------------------------------------------------------------
# 5. Concurrent single-use apply
# ---------------------------------------------------------------------------


def test_concurrent_single_use_apply(companion: HardenedCompanion) -> None:
    with companion.mcp_client() as mcp:
        _mcp_scaffold_and_approve(companion, mcp, "agent.race")
        op_id = _op_id("race")
        prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": op_id,
                "operation": "source.create",
                "kit": "agent.race",
                "files": [
                    {
                        "path": "fl/race.lua",
                        "absent": True,
                        "content": "return function(ctx) return {raced = true} end\n",
                    }
                ],
            },
        )
        assert prop["ok"], prop
        pid = _extract_proposal_id(prop)
        companion.approve(pid, "approve race apply")

    barrier = threading.Barrier(2, timeout=10)

    def _apply_once() -> dict[str, Any]:
        with companion.mcp_client() as client:
            barrier.wait()
            return client.call_tool("sentinel_proposal_apply", {"id": pid})

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_apply_once)
        f2 = pool.submit(_apply_once)
        r1, r2 = f1.result(), f2.result()

    assert r1["ok"] and r2["ok"], (r1, r2)
    # Replay returns identical confirmed receipt.
    with companion.mcp_client() as mcp:
        replay = mcp.call_tool("sentinel_proposal_apply", {"id": pid})
        assert replay["ok"], replay
        op_rec = mcp.call_tool("sentinel_operation_get", {"id": op_id})
        assert op_rec["ok"], op_rec
        assert r1.get("operation", r1.get("receipt")) == r2.get("operation", r2.get("receipt"))


# ---------------------------------------------------------------------------
# 6. Restart recovery
# ---------------------------------------------------------------------------


def test_restart_recovery(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)
    op_id = _op_id("restart")

    with companion.mcp_client() as mcp:
        _mcp_scaffold_and_approve(companion, mcp, "agent.restart")
        prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": op_id,
                "operation": "source.create",
                "kit": "agent.restart",
                "files": [
                    {
                        "path": "fl/survive.lua",
                        "absent": True,
                        "content": "return function(ctx) return {survived = true} end\n",
                    }
                ],
            },
        )
        assert prop["ok"], prop
        pid = _extract_proposal_id(prop)
        companion.approve(pid, "approve before restart")

    # Restart #1: approved proposal must survive.
    companion.restart()

    with companion.mcp_client() as mcp:
        fetched = mcp.call_tool("sentinel_proposal_get", {"id": pid})
        assert fetched["ok"], fetched
        applied = mcp.call_tool("sentinel_proposal_apply", {"id": pid})
        assert applied["ok"], applied

    # Restart #2: confirmed operation receipt must survive.
    companion.restart()

    with companion.mcp_client() as mcp:
        mcp_op = mcp.call_tool("sentinel_operation_get", {"id": op_id})
        assert mcp_op["ok"], mcp_op

    # Also verify via GET /v2/operations/{id} as the owning principal (mcp) and confirm
    # Hermes remains healthy after restart.
    status, body = _unix_request(
        str(companion.socket_path),
        "GET",
        f"/v2/operations/{op_id}",
        companion.mcp_token,
    )
    assert status == 200 and body.get("ok"), (status, body)
    assert hermes.handle("sentinel_target", {"action": "capabilities"})["ok"]


# ---------------------------------------------------------------------------
# 7. Redaction & opaque secrets
# ---------------------------------------------------------------------------


def test_redaction_and_opaque_secrets(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)
    hermes_secrets = hermes.handle("sentinel_secret", {"action": "list"})
    assert hermes_secrets["ok"], hermes_secrets
    hermes_blob = json.dumps(hermes_secrets)
    assert SYNTHETIC_SECRET_NAME in hermes_blob
    assert SYNTHETIC_SECRET_VALUE not in hermes_blob

    with companion.mcp_client() as mcp:
        mcp_secrets = mcp.call_tool("sentinel_secrets_list", {})
        assert mcp_secrets["ok"], mcp_secrets
        assert SYNTHETIC_SECRET_NAME in mcp_secrets.get("secrets", [])
        assert SYNTHETIC_SECRET_VALUE not in json.dumps(mcp_secrets)


# ---------------------------------------------------------------------------
# 8. Cross-client isolation & cross-harness Yin-Yang portability
# ---------------------------------------------------------------------------


def test_cross_client_isolation_and_yinyang_portability(
    companion: HardenedCompanion, monkeypatch: pytest.MonkeyPatch
) -> None:
    hermes = companion.hermes_runtime(monkeypatch)

    with companion.mcp_client() as mcp:
        _mcp_scaffold_and_approve(companion, mcp, "agent.crm")

        # Cross-client isolation: Hermes creates a proposal; MCP cannot see/touch it.
        h_prop = hermes.handle(
            "sentinel_source",
            {
                "action": "create",
                "kit": "agent.crm",
                "name": "hermes_only",
                "text": "return function(ctx) return {owner = 'hermes'} end\n",
            },
        )
        assert h_prop["status"] == "approval_required", h_prop
        h_pid = _extract_proposal_id(h_prop)

        mcp_list = mcp.call_tool("sentinel_proposal_list", {})
        assert h_pid not in json.dumps(mcp_list)
        assert not mcp.call_tool("sentinel_proposal_get", {"id": h_pid})["ok"]
        assert not mcp.call_tool("sentinel_proposal_cancel", {"id": h_pid})["ok"]
        assert not mcp.call_tool("sentinel_proposal_apply", {"id": h_pid})["ok"]

        # Cross-client isolation: MCP creates a proposal; Hermes cannot see/touch it.
        m_prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("mcp-only"),
                "operation": "source.create",
                "kit": "agent.crm",
                "files": [
                    {
                        "path": "fl/mcp_only.lua",
                        "absent": True,
                        "content": "return function(ctx) return {owner = 'mcp'} end\n",
                    }
                ],
            },
        )
        assert m_prop["ok"], m_prop
        m_pid = _extract_proposal_id(m_prop)

        h_list = hermes.handle("sentinel_proposal", {"action": "list"})
        assert m_pid not in json.dumps(h_list)
        assert not hermes.handle("sentinel_proposal", {"action": "get", "proposal_id": m_pid})[
            "ok"
        ]
        assert not hermes.handle("sentinel_proposal", {"action": "cancel", "proposal_id": m_pid})[
            "ok"
        ]
        assert not hermes.handle("sentinel_proposal", {"action": "apply", "proposal_id": m_pid})[
            "ok"
        ]

        # Yin-Yang portability: MCP authors multi-file kit (Lua flow + YAML test).
        yy_prop = mcp.call_tool(
            "sentinel_proposal_create",
            {
                "operation_id": _op_id("yinyang"),
                "operation": "source.create",
                "kit": "agent.crm",
                "files": [
                    {
                        "path": "fl/lookup.lua",
                        "absent": True,
                        "content": (
                            "return function(ctx)\n"
                            "  return {customer = ctx.input.id or 42, status = 'active'}\n"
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
                            "  expect: {result: {customer: 7, status: active}}\n"
                        ),
                    },
                ],
            },
        )
        assert yy_prop["ok"], yy_prop
        yy_pid = _extract_proposal_id(yy_prop)
        companion.approve(yy_pid, "approve yinyang lookup kit")
        assert mcp.call_tool("sentinel_proposal_apply", {"id": yy_pid})["ok"]

        sre_test = mcp.call_tool("sentinel_sre_test", {})
        assert sre_test["ok"], sre_test

    # Hermes inspects and invokes the kit authored via snlite mcp.
    kits = hermes.handle("sentinel_kit", {"action": "list"})
    assert kits["ok"] and any(
        k.get("namespace") == "agent" and k.get("kit_name") == "crm"
        for k in kits["data"].get("kits", [])
    ), kits

    src = hermes.handle(
        "sentinel_source", {"action": "get", "path": "agent.crm/fl/lookup.lua"}
    )
    assert src["ok"] and "customer" in json.dumps(src)

    flows = hermes.handle("sentinel_flow", {"action": "list"})
    assert flows["ok"] and "lookup" in json.dumps(flows)

    run_plan = hermes.handle(
        "sentinel_flow",
        {"action": "run", "kit": "agent.crm", "name": "lookup", "input": {"id": 9}},
    )
    if run_plan.get("status") == "approval_required":
        run_pid = _extract_proposal_id(run_plan)
        companion.approve(run_pid, "approve hermes flow run")
        run_done = hermes.handle(
            "sentinel_flow",
            {
                "action": "run",
                "kit": "agent.crm",
                "name": "lookup",
                "input": {"id": 9},
                "operation_id": run_plan["operation_id"],
            },
        )
    else:
        run_done = run_plan
    assert run_done["ok"], run_done
    flow_result = run_done["data"].get("result")
    if flow_result is None and isinstance(run_done["data"].get("receipt"), dict):
        flow_result = run_done["data"]["receipt"].get("result")
    if flow_result is None and run_done.get("execution_id"):
        ex = hermes.handle(
            "sentinel_execution", {"action": "get", "execution_id": run_done["execution_id"]}
        )
        assert ex["ok"], ex
        flow_result = ex["data"].get("result")
    assert flow_result == {"customer": 9, "status": "active"}, run_done

    # After both harnesses close, native `snlitedev sre test` still runs cleanly.
    native_test = companion.cli("sre", "test")
    assert native_test.returncode == 0
