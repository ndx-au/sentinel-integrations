import json

import pytest

from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.authoring import Authoring
from ndx_sentinel.models import SentinelError
from ndx_sentinel.stores import Stores
from ndx_sentinel.workspace import Workspace


class RecordingClient:
    def __init__(self, target):
        self.target = target
        self.calls = []
        self.failure = None

    def identity(self):
        return {"principal": "test", "edition": "companion"}

    def flow(self, kit, name, **kwargs):
        self.calls.append((kit, name, kwargs))
        if self.failure:
            raise self.failure
        return {"id": "ex-1", "status": "completed", "result": {"ok": True}}


@pytest.fixture
def setup_runtime(runtime):
    authoring = Authoring(Workspace(runtime.targets().get("personal")))
    Stores(authoring).create("agent.quotes", "quotes", [{"name": "id", "type": "integer"}])
    import base64
    import secrets

    config = authoring.ws.root / ".sentinel/control.json"
    config.parent.chmod(0o700)
    config.write_text(json.dumps({"key": base64.b64encode(secrets.token_bytes(32)).decode()}))
    config.chmod(0o600)
    client = RecordingClient(runtime.targets().get("personal"))
    runtime.client_factory = lambda _: client
    return runtime, client, authoring


def test_c3_requires_human_exact_once(setup_runtime):
    runtime, client, _ = setup_runtime
    args = {"action": "drop", "kit": "agent.quotes", "name": "quotes"}
    denied = runtime.handle("sentinel_store", args)
    assert denied["status"] == "approval_required" and client.calls == []
    op = denied["operation_id"]
    Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "verified-human"))
    result = runtime.handle("sentinel_store", {**args, "operation_id": op})
    assert result["ok"] and len(client.calls) == 1
    replay = runtime.handle("sentinel_store", {**args, "operation_id": op})
    assert replay["status"] == "conflict" and len(client.calls) == 1


def test_direct_destructive_flow_cannot_be_disguised_as_safe(setup_runtime):
    runtime, client, _ = setup_runtime
    result = runtime.handle(
        "sentinel_flow", {"action": "run", "kit": "agent.quotes", "name": "quotes_drop"}
    )
    assert result["status"] == "approval_required" and not client.calls


@pytest.mark.parametrize("tamper", ["args", "revision"])
def test_changed_approval_never_dispatches(setup_runtime, tamper):
    runtime, client, authoring = setup_runtime
    args = {"action": "drop", "kit": "agent.quotes", "name": "quotes"}
    result = runtime.handle("sentinel_store", args)
    op = result["operation_id"]
    Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "verified-human"))
    if tamper == "args":
        args["name"] = "other"
    else:
        (authoring.ws.root / "sentinel.yaml").write_text("name: changed\n")
    result = runtime.handle("sentinel_store", {**args, "operation_id": op})
    assert result["status"] == "conflict" and not client.calls


def test_lost_response_is_never_repeated(setup_runtime):
    runtime, client, _ = setup_runtime
    client.failure = SentinelError("unknown_outcome", "Lost response")
    args = {
        "action": "insert",
        "kit": "agent.quotes",
        "name": "quotes",
        "values": [{"column": "id", "value": 1}],
    }
    result = runtime.handle("sentinel_store", args)
    assert result["status"] == "unknown_outcome"
    assert runtime.journal.get(result["operation_id"])["state"] == "unknown_outcome"
    result = runtime.handle("sentinel_store", {**args, "operation_id": result["operation_id"]})
    assert result["status"] == "conflict" and len(client.calls) == 1


@pytest.mark.parametrize(
    "args",
    [
        {"action": "list", "target": "unknown"},
        {"action": "list", "origin": "http://127.0.0.1"},
        {"action": "list", "approved": True},
    ],
)
def test_handler_boundary_without_hooks(runtime, args):
    assert runtime.handle("sentinel_kit", args)["status"] == "denied"


def test_unknown_test_code_requires_approval(runtime):
    root = Workspace(runtime.targets().get("personal")).root
    (root / "unknown_test.lua").write_text("function test_unknown() end")
    assert runtime.handle("sentinel_test", {"action": "test"})["status"] == "approval_required"


def test_requester_and_session_target_isolation(runtime):
    from ndx_sentinel.commands import command
    from ndx_sentinel.targets import Target

    runtime.registry.targets["lab"] = Target(
        "lab", mode="mesh", socket="/run/example.sock", identity="ndi:example012345678"
    )
    select = command(runtime, "sentinel-target")
    assert json.loads(select("use lab", session_key="one"))["ok"]
    assert runtime.defaults == {"one": "lab"}
    assert not json.loads(select("use unknown", session_key="two"))["ok"]


def test_git_paths_and_fixed_cli(runtime, monkeypatch):
    ws = Workspace(runtime.targets().get("personal"))
    calls = []
    monkeypatch.setattr(ws, "_run", lambda args, **kwargs: calls.append(args) or {})
    ws.cli("flow_new", kit="agent.quotes", name="summary")
    assert calls[0][1:5] == ["sre", "flow", "new", "summary"]
    assert "-p" in calls[0] and "--no-commit" in calls[0]
    for action in ("push", "pull", "reset", "shell"):
        with pytest.raises(SentinelError):
            ws.git(action)
    with pytest.raises(SentinelError):
        ws.git("add", paths=["../private"])


def test_replaying_pending_operation_never_changes_its_state(setup_runtime):
    runtime, client, _ = setup_runtime
    client.flow = lambda *args, **kw: {"id": "ex-queued", "status": "queued"}
    args = {
        "action": "insert",
        "kit": "agent.quotes",
        "name": "quotes",
        "values": [{"column": "id", "value": 1}],
    }
    queued = runtime.handle("sentinel_store", args)
    assert queued["ok"] and queued["status"] == "pending"
    replay = runtime.handle("sentinel_store", {**args, "operation_id": queued["operation_id"]})
    assert replay["status"] == "conflict"
    assert runtime.journal.get(queued["operation_id"])["state"] == "dispatched"


def test_existing_local_root_does_not_automatically_gain_personal_authority(runtime):
    root = Workspace(runtime.targets().get("personal")).root
    (root / ".sentinel/personal.json").unlink()
    result = runtime.handle(
        "sentinel_store",
        {
            "action": "create",
            "kit": "agent.quotes",
            "name": "quotes",
            "columns": [{"name": "id", "type": "integer"}],
        },
    )
    assert result["status"] == "approval_required"
