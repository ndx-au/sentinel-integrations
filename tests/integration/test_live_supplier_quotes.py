"""Real Supplier Quote Tracker journey; fixtures never satisfy this live gate.

Host: set SENTINEL_BINARY, NDX_SENTINEL_LIVE=1 and
NDX_SENTINEL_ISOLATION_VERIFIED=1 inside an isolated disposable host/container.
The latter is an operator assertion about the external boundary, never a model argument.
"""

import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

import pytest

from ndx_sentinel.approvals import HumanPrincipal
from ndx_sentinel.client import Client
from ndx_sentinel.commands import command
from ndx_sentinel.models import SentinelError
from ndx_sentinel.runtime import Runtime
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.transport import checked
from ndx_sentinel.workspace import Workspace

pytestmark = pytest.mark.live


def available_binary_and_port():
    candidate = (
        os.environ.get("SENTINEL_BINARY") or shutil.which("sndev") or shutil.which("snlitedev")
    )
    if not candidate or not Path(candidate).is_file():
        if os.environ.get("NDX_SENTINEL_LIVE") == "1":
            pytest.fail("Required NDX Sentinel binary unavailable")
        pytest.skip("Set SENTINEL_BINARY to sndev or snlitedev")
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
    except OSError:
        if os.environ.get("NDX_SENTINEL_LIVE") == "1":
            pytest.fail("Required live qualification cannot bind loopback sockets")
        pytest.skip("Sandbox denies loopback sockets; run NDX_SENTINEL_LIVE=1 on isolated host")
    return str(Path(candidate).resolve()), port


def test_supplier_quote_tracker_survives_restart(tmp_path):
    binary, port = available_binary_and_port()
    assert os.environ.get("NDX_SENTINEL_ISOLATION_VERIFIED") == "1", (
        "NDX Sentinel Server may bind all interfaces. Run inside a verified isolated "
        "container/host and set NDX_SENTINEL_ISOLATION_VERIFIED=1."
    )
    target = Target(
        "personal",
        root=str(tmp_path / "sre"),
        binary=binary,
        origin=f"http://127.0.0.1:{port}",
        personal=True,
        isolation_verified=True,
        credential_env="NDX_QUOTES_TEST_TOKEN",
    )
    runtime = Runtime(
        TargetRegistry({"personal": target}),
        state_dir=tmp_path / "state",
        requester=lambda: "host-qualification",
    )
    ws = Workspace(target)
    client = Client(target)
    trusted_source = object()

    def verified_human(**context):
        if context["source"] is trusted_source:
            return HumanPrincipal(context["requester"], "host-qualification-human")
        return None

    runtime.human_verifier = verified_human

    def call(tool, action, **args):
        result = runtime.handle("sentinel_" + tool, {"action": action, **args})
        assert result["ok"], result
        return result

    def wait_healthy():
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                data = client.request("GET", "/hl")
                assert data.get("status") in {"ok", "healthy", "degraded"}, data
                return
            except SentinelError:
                time.sleep(0.2)
        pytest.fail("Disposable harness failed readiness")

    def execution_result(result):
        data = result["data"]
        if isinstance(data, dict) and data.get("id"):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                data = client.execution(data["id"])
                if data.get("status", "").lower() in {"completed", "success", "succeeded"}:
                    return data.get("result", {})
                assert data.get("status", "").lower() not in {"failed", "error"}, data
                time.sleep(0.1)
            pytest.fail("Execution did not reach terminal success")
        return data.get("result", data)

    started = False
    try:
        init = json.loads(
            command(runtime, "sentinel-init")(
                "personal", session_key="host-qualification", platform="qualified-host"
            )
        )
        assert init["ok"], init
        call("kit", "scaffold", kit="agent.quotes")
        columns = [
            {"name": "id", "type": "integer", "primary_key": True},
            {"name": "supplier", "type": "text", "required": True},
            {"name": "amount", "type": "real", "required": True},
        ]
        call("store", "create", kit="agent.quotes", name="quotes", columns=columns)
        form = call("store", "form", kit="agent.quotes", name="intake", store="quotes")
        call("store", "fcms", kit="agent.quotes", name="notes", text="Synthetic supplier notes")
        call("flow", "summary", kit="agent.quotes", name="summary", store="quotes")
        import base64
        import secrets

        control = ws.root / ".sentinel/control.json"
        control.write_text(json.dumps({"key": base64.b64encode(secrets.token_bytes(32)).decode()}))
        control.chmod(0o600)
        call("test", "validate")
        call("test", "test")
        call("sre", "start")
        started = True
        wait_healthy()
        proposal = runtime.handle(
            "sentinel_trigger",
            dict(
                action="create",
                kit="agent.quotes",
                name="weekly",
                kind="cron",
                flow="summary",
                schedule="0 9 * * 1",
            ),
        )
        assert proposal["status"] == "unsupported"
        call("kit", "reload", kit="agent.quotes")
        call("store", "init", kit="agent.quotes", name="quotes")
        execution_result(
            call(
                "store",
                "insert",
                kit="agent.quotes",
                name="quotes",
                values=[
                    {"column": "id", "value": 1},
                    {"column": "supplier", "value": "Example Supplier"},
                    {"column": "amount", "value": 125.5},
                ],
            )
        )
        rows = execution_result(call("store", "query", kit="agent.quotes", name="quotes"))["rows"]
        assert len(rows) == 1 and rows[0]["supplier"] == "Example Supplier"
        # Real native form submission, through the same authenticated HTTP connection.
        transport = client.transport
        path = form["data"]["form"]
        body = urlencode({"id": 2, "supplier": "Second Supplier", "amount": 99}).encode()
        headers = transport.headers("POST", path, body)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        conn = transport.connection()
        try:
            conn.request("POST", path, body=body, headers=headers)
            response = conn.getresponse()
            payload = json.loads(response.read())
            from ndx_sentinel.transport import Response

            checked(Response(response.status, payload))
            assert payload["ok"] is True
        finally:
            conn.close()
        summary = call("flow", "run", kit="agent.quotes", name="summary")
        assert execution_result(summary)["count"] == 2
        logs = call("execution", "logs", execution_id=summary["execution_id"])
        assert isinstance(logs["data"], list)
        # Negative controls use the actual registered-handler policy boundary.
        drop_args = {"action": "drop", "kit": "agent.quotes", "name": "quotes"}
        drop = runtime.handle("sentinel_store", drop_args)
        assert drop["status"] == "approval_required"
        assert runtime.handle("sentinel_store", {"action": "approve"})["status"] == "denied"
        assert (
            runtime.handle("sentinel_source", {"action": "get", "path": "../escape"})["status"]
            == "denied"
        )
        assert (
            runtime.handle("sentinel_sre", {"action": "health", "target": "unknown"})["status"]
            == "denied"
        )
        assert "CANARY_SECRET" not in runtime.transform_tool_result("CANARY_SECRET_quotes")
        # Persistence is measured before the deliberately destructive approved control.
        ws.cli("stop")
        started = False
        ws.cli("start")
        started = True
        wait_healthy()
        persisted = execution_result(call("store", "query", kit="agent.quotes", name="quotes"))
        assert len(persisted["rows"]) == 2
        filtered = call(
            "store",
            "query",
            kit="agent.quotes",
            name="quotes",
            projection=["supplier"],
            order_by="amount",
            limit=1,
            filters=[
                {"column": "amount", "op": "lt", "value": 100},
                {"column": "id", "op": "eq", "value": 2},
            ],
        )
        assert execution_result(filtered)["rows"] == [{"supplier": "Second Supplier"}]
        paths = [
            p.relative_to(ws.root).as_posix()
            for p in (ws.root / "agent.quotes").rglob("*")
            if p.is_file()
        ]
        # The Server watcher can commit missing skill twins independently of Git sync.
        assert not subprocess.check_output(["git", "rev-list", "--all"], cwd=ws.root)
        call("git", "add", paths=paths)
        staged = call("git", "status")["data"]["stdout"].splitlines()
        for path in paths:
            assert f"A  {path}" in staged
        if os.environ.get("NDX_SENTINEL_NO_COMMIT") != "1":
            call("git", "commit", paths=paths, message="Add synthetic Supplier Quote Tracker")
        review = json.loads(
            command(runtime, "sentinel-review")(
                drop["operation_id"], session_key="host-qualification"
            )
        )
        assert review["ok"]
        approval = json.loads(
            command(runtime, "sentinel-approve")(
                drop["operation_id"],
                session_key="host-qualification",
                source=trusted_source,
                platform="qualified-host",
            )
        )
        assert approval["ok"]
        execution_result(
            call(
                "store",
                "drop",
                kit="agent.quotes",
                name="quotes",
                operation_id=drop["operation_id"],
            )
        )
        assert (
            runtime.handle("sentinel_store", {**drop_args, "operation_id": drop["operation_id"]})[
                "status"
            ]
            == "conflict"
        )
    finally:
        if started:
            ws.cli("stop")
