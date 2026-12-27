"""Control wire, profile, and authorization regression controls."""

import json
import os
import secrets
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
import yaml

from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.client import Client
from ndx_sentinel.commands import command
from ndx_sentinel.models import SentinelError
from ndx_sentinel.runtime import ProfileRuntime
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.transport import Response, checked


@pytest.mark.parametrize(
    "code,status",
    [
        ("UNSUPPORTED", "unsupported"),
        ("DENIED", "denied"),
        ("STALE_AUTHORITY", "stale_authority"),
        ("APPROVAL_REQUIRED", "approval_required"),
        ("INTENT_CONFLICT", "conflict"),
        ("OUTCOME_UNCERTAIN", "unknown_outcome"),
    ],
)
def test_error_envelopes(code, status):
    with pytest.raises(SentinelError, match=code) as exc:
        checked(Response(200, dict(ok=False, err=code)))
    assert exc.value.status == status


@pytest.mark.parametrize("mode", ["local", "direct"])
def test_id_required_before_post(mode):
    target = Target(
        "personal",
        mode=mode,
        origin="https://api.example.test" if mode == "direct" else "http://127.0.0.1:8080",
    )
    with pytest.raises(SentinelError, match="operation ID"):
        Client(target).flow("agent.crm", "lookup", run=True)


def test_private_socket_and_no_downgrade(tmp_path):
    with pytest.raises(SentinelError):
        Target("personal", mode="unix", socket=str(tmp_path / "control.sock"))
    target = Target("personal", root=str(tmp_path))
    path = tmp_path / ".sentinel/control.sock"
    assert target.socket == str(path)
    path.parent.mkdir(mode=0o700)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(path))
        path.chmod(0o666)
        with pytest.raises(SentinelError, match="permissions"):
            Client(target).identity()
        path.chmod(0o600)
        path.parent.chmod(0o755)
        with pytest.raises(SentinelError, match="permissions"):
            Client(target).identity()


def test_parallel_credentials_and_approvals(tmp_path):
    key = "SENTINEL_PERSONAL_TOKEN"
    initial = os.getenv(key)
    barrier = Barrier(2)
    ids = [None, None]

    def exercise(i):
        root = tmp_path / str(i)
        state = root / ".sentinel"
        state.mkdir(mode=0o700, parents=True)
        token = secrets.token_hex()
        (state / "personal.json").touch()
        config = state / "config.json"
        config.write_text(json.dumps(dict(api=dict(tokens=[token]))))
        config.chmod(0o600)
        file = root / "targets.yaml"
        file.write_text(
            yaml.safe_dump(
                dict(
                    targets=dict(
                        personal=dict(
                            mode="local",
                            personal=True,
                            root=str(root),
                            credential_env=key,
                            transport=dict(type="tcp", endpoint=f"http://127.0.0.1:{8010 + i}"),
                        )
                    )
                )
            )
        )
        runtime = ProfileRuntime(
            TargetRegistry.load(file), state_dir=root / "journal", requester=lambda: "same"
        )
        target = runtime.targets().get("personal")
        transport = runtime.client_factory(target).transport
        row = runtime.journal.plan("same", "personal", "source.create", {}, "rev")
        ids[i] = row["id"]
        Approvals(runtime.journal).approve(ids[i], HumanPrincipal("same", "operator"))
        barrier.wait(timeout=5)
        assert transport.url.port == 8010 + i
        auth = transport.headers("GET", "/v2/identity", b"")["Authorization"]
        assert secrets.compare_digest(auth, "Bearer " + token)
        with pytest.raises(SentinelError, match="Unknown operation"):
            runtime.journal.get(ids[1 - i])

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(exercise, range(2)))
    assert os.getenv(key) == initial


def test_expired_operator_code_and_self_approval(runtime):
    plan = runtime.handle(
        "sentinel_source",
        dict(action="create", kit="agent.crm", name="lookup", text="return function(ctx) end"),
    )
    op = plan["operation_id"]
    with pytest.raises(SentinelError):
        Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "session-a"))
    code = json.loads(
        command(runtime, "sentinel-review")(op, session_key="session-a", platform="chat")
    )["challenge"]
    with runtime.journal.connect() as db:
        db.execute("UPDATE reviews SET deadline=0")
    runtime.human_verifier = lambda **kw: HumanPrincipal(kw["requester"], "human")
    result = json.loads(
        command(runtime, "sentinel-approve")(
            op + " " + code, session_key="operator", platform="cli"
        )
    )
    assert result["status"] == "denied"
    assert runtime.journal.get(op)["state"] == "planned"
