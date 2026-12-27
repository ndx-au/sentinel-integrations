"""Broker protocol checks using real HTTP framing on AF_UNIX sockets."""

import base64
import http.client
import io
import json
import os
import socket
import socketserver
import stat
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler
from types import SimpleNamespace

import pytest

from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.client import Client
from ndx_sentinel.commands import command
from ndx_sentinel.models import SentinelError
from ndx_sentinel.targets import Target
from ndx_sentinel.transport import checked, mesh
from ndx_sentinel.transport.mesh import MeshTransport, verify_broker_socket

PEER = "ndi:example012345678"
NAME = "example.ndx.internal"
KIT = "agent.quotes"
FLOW = {"name": "export", "flow": KIT + "/send"}
TARGET = Target(
    "mesh",
    mode="mesh",
    environment="production",
    socket="/run/example.sock",
    identity=PEER,
    mesh_name=NAME,
    origin="https://unused.example.test",
    secret_refs=("ref",),
)


@pytest.mark.parametrize(
    "changes",
    [
        {"socket": ""},
        {"socket": "relative"},
        {"identity": "", "mesh_name": ""},
        {"identity": "ndi:example"},
        {"identity": "ndi:" + "A" * 16},
        {"personal": True},
        *(
            {"mesh_name": n}
            for n in [
                "ndx.internal",
                "-x." + NAME,
                "x-." + NAME,
                "X." + NAME,
                "x.." + NAME,
                "https://" + NAME,
                NAME + ":80",
                NAME + "/",
                NAME + " ",
                "a" * 64 + "." + NAME,
            ]
        ),
    ],
)
def test_invalid_mesh_target(changes):
    with pytest.raises(SentinelError) as error:
        replace(TARGET, **changes)
    assert error.value.status == "denied"


def test_untrusted_path(tmp_path):
    file = tmp_path / "regular"
    file.touch(mode=0o600)
    link = tmp_path / "link"
    link.symlink_to(tmp_path)
    for path in ("relative", file, link / "missing"):
        with pytest.raises(SentinelError) as error:
            verify_broker_socket(str(path))
        assert error.value.status == "denied"
    with pytest.raises(SentinelError) as error:
        verify_broker_socket(str(tmp_path / "missing"))
    assert error.value.status == "unavailable"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, nonce="", status=200):
        self.send_response(status)
        if nonce:
            self.send_header("Ndx-Request-Id", nonce)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode() if status == 200 else (data + "\n").encode())

    def do_GET(self):
        b = self.server.state
        b.requests.append((self.headers["Host"], self.path))
        if self.path == "/broker/v1/identity":
            nonce = f"nonce-{len(b.requests)}" if b.issue else ""
            b.issued.add(nonce)
            self.reply({"device_id": "ndi:broker0123456789"}, nonce)
        elif self.path == "/broker/v1/resolve?name=" + NAME:
            self.reply({"device_id": b.resolved, "stale": b.stale})
        else:
            self.reply("MALFORMED", status=403)

    def do_POST(self):
        b = self.server.state
        b.requests.append((self.headers["Host"], self.path))
        call = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        nonce = self.headers["Ndx-Request-Id"]
        if nonce not in b.issued:
            return self.reply("REPLAY", status=403)
        b.issued.remove(nonce)
        b.used.append(nonce)
        if self.path != "/broker/v1/call" or self.headers["Content-Type"] != "application/json":
            return self.reply("MALFORMED", status=403)
        b.calls.append(call)
        if b.error:
            return self.reply(b.error, status=429 if b.error == "LIMIT" else 403)
        health = dict(identity=b.identity, generation=1)
        value = {
            "health-read": health,
            "inventory-read": dict(**health, kits=[KIT, "foreign.kit"], name="example"),
            "flow-list": [
                FLOW,
                {"name": "other", "flow": "foreign.kit/send"},
                {"name": "alias", "flow": "agent-other:run"},
            ],
            "flow-invoke": {"execution_id": "job-1"},
            "execution-read": {"execution_id": "job-1", "status": "completed"},
        }[call["service_name"]]
        self.reply(
            b.override
            or dict(
                status=200, headers={}, body=base64.b64encode(json.dumps(value).encode()).decode()
            )
        )


def state(target):
    return SimpleNamespace(
        target=target,
        requests=[],
        calls=[],
        issued=set(),
        used=[],
        error="",
        identity=PEER,
        resolved=PEER,
        stale=False,
        issue=True,
        override=None,
    )


@pytest.fixture
def broker(monkeypatch):
    # Exercise http.client and the handler in memory even when bind/send are blocked.
    b = state(TARGET)

    class Buffer:
        def __init__(self):
            self.data = io.BytesIO()

        def sendall(self, data):
            self.data.write(data)

        def makefile(self, *args):
            self.data.seek(0)
            return self.data

        def close(self):
            pass

    class Exchange(Buffer):
        def makefile(self, *args):
            response = Buffer()
            request = SimpleNamespace(makefile=super().makefile, sendall=response.sendall)
            Handler(request, (), SimpleNamespace(state=b))
            return response.makefile()

    def connect(conn):
        assert conn.path == TARGET.socket
        conn.sock = Exchange()

    monkeypatch.setattr(mesh.UnixConnection, "connect", connect)
    monkeypatch.setattr(mesh, "verify_broker_socket", lambda path: None)
    return b


@pytest.mark.parametrize(
    "mode,parent,uid", [(0o644, 0o700, 0), (0o600, 0o720, 0), (0o600, 0o700, 1)]
)
def test_socket_metadata(tmp_path, monkeypatch, mode, parent, uid):
    path = tmp_path / "sock"
    tmp_path.chmod(parent)
    original = os.lstat

    def metadata(candidate):
        if candidate == str(path):
            return SimpleNamespace(st_mode=stat.S_IFSOCK | mode, st_uid=os.geteuid() + uid)
        return original(candidate)

    with monkeypatch.context() as patch:
        patch.setattr(os, "lstat", metadata)
        with pytest.raises(SentinelError) as error:
            verify_broker_socket(str(path))
        assert error.value.status == "denied"


def test_filesystem_broker(tmp_path):
    path = tmp_path / "sock"
    try:
        server = socketserver.UnixStreamServer(str(path), Handler)
    except PermissionError:
        pytest.skip("AF_UNIX bind blocked")
    with server:
        server.state = state(replace(TARGET, socket=str(path)))
        path.chmod(0o600)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            assert Client(server.state.target).health()["identity"] == PEER
            count = len(server.state.requests)
            link = tmp_path / "link"
            link.symlink_to(path)
            for candidate, mode, parent in [
                (link, 0o600, 0o700),
                (path, 0o644, 0o700),
                (path, 0o600, 0o720),
            ]:
                path.chmod(mode)
                tmp_path.chmod(parent)
                with pytest.raises(SentinelError) as error:
                    Client(replace(TARGET, socket=str(candidate))).health()
                assert error.value.status == "denied"
                assert len(server.state.requests) == count
        finally:
            tmp_path.chmod(0o700)
            server.shutdown()
            thread.join()


@pytest.mark.parametrize(
    "code",
    [
        "REVOKED",
        "DENIED",
        "EXPIRED",
        "ROLLBACK",
        "EQUIVOCATION",
        "TRUST",
        "POLICY",
        "SCOPE",
        "SIGNATURE",
        "STALE",
        "LIMIT",
        "UNAVAILABLE",
        "REPLAY",
        "MALFORMED",
        "unknown",
    ],
)
def test_wire_errors(broker, code):
    broker.error = code
    with pytest.raises(SentinelError) as error:
        Client(TARGET).health()
    expected = "denied"
    if code == "REPLAY":
        expected = "conflict"
    elif code in {"STALE", "LIMIT", "UNAVAILABLE", "MALFORMED", "unknown"}:
        expected = "unavailable"
    assert error.value.status == expected


def test_nonce_and_name(broker):
    wire = MeshTransport(replace(TARGET, identity=""))
    wire.call("health-read", path="/ops/v1/health")
    call = broker.calls[0]
    assert call == dict(
        name=NAME,
        action="read",
        method="GET",
        consequence=1,
        service_name="health-read",
        path="/ops/v1/health",
    )
    with pytest.raises(SentinelError) as error:
        wire._exchange("call", call, broker.used[0])
    assert error.value.status == "conflict"
    broker.issue = False
    with pytest.raises(SentinelError, match="nonce"):
        wire.call("health-read", path="/ops/v1/health")
    assert len(broker.calls) == 1


@pytest.mark.parametrize("body", ["!!!", "eA==", 123, None, ""])
def test_decode(broker, body):
    broker.override = {"status": 204, "body": body}
    wire = MeshTransport(replace(TARGET, mesh_name=""))
    if body in (None, ""):
        result = wire.call("health-read", path="/ops/v1/health")
        assert (result.status, result.data) == (204, {})
    else:
        with pytest.raises(SentinelError, match="Malformed"):
            wire.call("health-read", path="/ops/v1/health")


def test_binding(broker, runtime):
    runtime.registry.targets["mesh"] = TARGET
    broker.resolved = "different"
    with pytest.raises(SentinelError, match="Resolved mesh device identity mismatch"):
        Client(TARGET).health()
    assert not broker.calls
    broker.resolved = PEER
    broker.identity = "other"
    for action in (Client(TARGET).health, lambda: Client(TARGET).catalog("kit")):
        with pytest.raises(SentinelError, match="Mesh peer identity mismatch") as error:
            action()
        assert error.value.status == "denied"
    report = json.loads(command(runtime, "sentinel-doctor")("mesh"))
    assert report["doctor"]["mesh_operations"] == "unavailable"


def test_runtime(broker, runtime):
    runtime.registry.targets["mesh"] = TARGET

    def call(tool, action, **args):
        return runtime.handle("sentinel_" + tool, dict(target="mesh", action=action, **args))

    caps = call("target", "capabilities")["data"]
    assert caps["mesh_operations"] and caps["transport"] == "mesh"
    assert call("secret", "refs")["data"]["refs"] == ["ref"]
    assert not broker.requests
    doctor = json.loads(command(runtime, "sentinel-doctor")("mesh"))["doctor"]
    assert (doctor["mesh_operations"], doctor["identity"], doctor["generation"]) == (
        "available",
        PEER,
        1,
    )
    assert call("sre", "health")["data"]["identity"] == PEER
    assert call("kit", "list")["data"] == dict(
        name="example",
        generation=1,
        identity=PEER,
        kits=[dict(name=KIT, namespace="agent", kit_name="quotes")],
    )
    assert [f["name"] for f in call("flow", "list")["data"]["flows"]] == ["export", "alias"]
    for name in ("send", "export"):
        assert call("flow", "get", kit=KIT, name=name)["data"] == FLOW
    assert call("flow", "get", kit="agent.other", name="run")["data"]["name"] == "alias"
    for kit, name in [(KIT, "alias"), ("foreign.kit", "send"), (KIT, "missing")]:
        assert call("flow", "get", kit=kit, name=name)["status"] == "denied"
    args = dict(kit=KIT, name="send")
    before = len(broker.calls)
    planned = call("flow", "run", **args)
    assert planned["consequence"] == "C3" and planned["status"] == "approval_required"
    assert len(broker.calls) == before
    op = planned["operation_id"]
    Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "reviewer"))
    result = call("flow", "run", operation_id=op, **args)
    assert result["status"] == "pending"
    assert result["data"]["id"] == result["data"]["execution_id"] == "job-1"
    invocation = broker.calls[-1].copy()
    assert json.loads(base64.b64decode(invocation.pop("body"))) == dict(
        operation_id=op, name="export", params={}
    )
    assert invocation == dict(
        target_device_id=PEER,
        service_name="flow-invoke",
        method="POST",
        path="/ops/v1/invocations",
        operation_id=op,
        action="invoke",
        consequence=2,
        content_type="application/json",
    )
    before = len(broker.calls)
    assert call("flow", "run", operation_id=op, **args)["status"] == "conflict"
    assert len(broker.calls) == before
    assert call("execution", "get", execution_id="job-1")["data"]["id"] == "job-1"
    assert call("execution", "reconcile", operation_id=op)["data"]["state"] == "confirmed"
    assert broker.calls[-1]["path"] == "/ops/v1/executions/job-1"
    assert all(host == "broker" for host, _ in broker.requests)
    assert len(set(broker.used)) == len(broker.calls)
    for c in broker.calls:
        if c["method"] == "GET":
            assert set(c) == {
                "target_device_id",
                "method",
                "action",
                "consequence",
                "service_name",
                "path",
            }


def test_unsupported(runtime, monkeypatch):
    runtime.registry.targets["mesh"] = TARGET
    monkeypatch.setattr(socket, "socket", lambda *a, **kw: pytest.fail("unexpected socket"))
    for op, extra in [
        ("source.get", {"path": "example"}),
        ("trigger.list", {}),
        ("store.drop", dict(kit=KIT, name="x")),
        ("git.log", {}),
        ("test.test", {}),
        ("execution.list", {}),
        ("secret.list", {}),
        ("execution.logs", {"execution_id": "job-1"}),
        *(("sre." + a, {}) for a in ["init", "status", "start", "stop", "reload"]),
        *(("kit." + a, dict(kit=KIT)) for a in ["reload", "scaffold"]),
    ]:
        tool, action = op.split(".")
        assert (
            runtime.handle("sentinel_" + tool, dict(action=action, target="mesh", **extra))[
                "status"
            ]
            == "unsupported"
        )
    assert (
        runtime.handle(
            "sentinel_flow", dict(action="rehearse", target="mesh", kit=KIT, name="send")
        )["status"]
        == "denied"
    )
    with pytest.raises(SentinelError, match="Direct HTTP"):
        MeshTransport(TARGET).stream("/ex")


@pytest.mark.parametrize("failure", [ConnectionRefusedError, TimeoutError])
def test_no_retry_or_fallback(monkeypatch, failure):
    attempts = []

    def fail(conn):
        attempts.append(conn.path)
        raise failure

    monkeypatch.setattr(mesh, "verify_broker_socket", lambda path: None)
    monkeypatch.setattr(mesh.UnixConnection, "connect", fail)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: pytest.fail("TCP fallback"))
    with pytest.raises(SentinelError) as error:
        Client(TARGET).health()
    assert error.value.status == "unavailable" and attempts == [TARGET.socket]


def test_recheck_before_post(broker, monkeypatch):
    # Replace the socket's trust verdict after nonce issuance.
    def verify(path):
        if broker.issued:
            raise SentinelError("denied", "Socket replaced")

    monkeypatch.setattr(mesh, "verify_broker_socket", verify)
    with pytest.raises(SentinelError, match="Socket replaced"):
        Client(TARGET).health()
    assert not broker.calls


def test_missing_operation_id(broker):
    with pytest.raises(SentinelError, match="journal"):
        Client(TARGET).flow(KIT, "send", run=True)
    assert not broker.requests


@pytest.mark.parametrize(
    "status, expected_state",
    [("failed", "failed"), ("SUCCESS", "confirmed"), ("FAILED", "failed"), ("CANCELLED", "failed")],
)
def test_execution_evidence(broker, runtime, status, expected_state):
    runtime.registry.targets["mesh"] = TARGET
    args = dict(action="run", target="mesh", kit=KIT, name="send")
    op = runtime.handle("sentinel_flow", args)["operation_id"]
    Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "reviewer"))
    assert runtime.handle("sentinel_flow", dict(args, operation_id=op))["status"] == "pending"
    body = json.dumps({"execution_id": "job-1", "status": status}).encode()
    broker.override = dict(status=200, body=base64.b64encode(body).decode())
    lookup = runtime.handle(
        "sentinel_execution", dict(action="get", target="mesh", execution_id="job-1")
    )
    assert broker.calls[-1]["path"] == "/ops/v1/executions/job-1"
    assert lookup["data"]["status"] == status.lower()
    result = runtime.handle(
        "sentinel_execution", dict(action="reconcile", target="mesh", operation_id=op)
    )
    assert result["data"]["state"] == expected_state


def test_stale_resolution(broker):
    broker.stale = True
    with pytest.raises(SentinelError) as error:
        Client(TARGET).health()
    assert error.value.status == "unavailable"
    assert all(path != "/broker/v1/call" for _, path in broker.requests)


@pytest.mark.parametrize(
    "status, code, expected",
    [
        (403, "SCOPE", "denied"),
        (409, "CONFLICT", "conflict"),
        (404, "NOT_FOUND", "failed"),
        (400, "INVALID", "failed"),
        (503, "DISPATCH", "failed"),
    ],
)
def test_plain_error(broker, status, code, expected):
    broker.override = dict(status=status, body=base64.b64encode(f"{code}\n".encode()).decode())
    response = MeshTransport(TARGET).call("health-read", path="/ops/v1/health")
    assert response.data == {"error": code}
    with pytest.raises(SentinelError) as error:
        checked(response)
    assert error.value.status == expected


@pytest.mark.parametrize(
    "failure, expected",
    [
        ("connect", "unavailable"),
        ("timeout", "unknown_outcome"),
        ("disconnect", "unknown_outcome"),
        ("outer_json", "unknown_outcome"),
        ("inner_json", "unknown_outcome"),
        ("base64", "unknown_outcome"),
        ("revoked", "denied"),
    ],
)
def test_invocation_failure(broker, runtime, monkeypatch, failure, expected):
    runtime.registry.targets["mesh"] = TARGET
    args = dict(action="run", target="mesh", kit=KIT, name="send")
    plan = runtime.handle("sentinel_flow", args)
    assert plan["consequence"] == "C3" and plan["status"] == "approval_required"
    op = args["operation_id"] = plan["operation_id"]
    Approvals(runtime.journal).approve(op, HumanPrincipal("session-a", "reviewer"))

    connect = mesh.UnixConnection.connect
    getresponse = mesh.UnixConnection.getresponse

    def connect_invocation(conn):
        # The catalog read consumed the first nonce. The next is for flow-invoke.
        if failure == "connect" and broker.calls and broker.issued:
            raise OSError
        connect(conn)

    def receive(conn):
        if broker.calls and broker.issued:
            if failure == "revoked":
                broker.error = "REVOKED"
            elif failure in {"inner_json", "base64"}:
                broker.override = dict(status=200, body="eA==" if failure == "inner_json" else "!")
        response = getresponse(conn)
        if broker.calls and broker.calls[-1]["service_name"] == "flow-invoke":
            if failure in {"timeout", "disconnect"}:
                response.close()
                raise TimeoutError if failure == "timeout" else http.client.RemoteDisconnected
            if failure == "outer_json":
                response.read = lambda size: b"{"
        return response

    monkeypatch.setattr(mesh.UnixConnection, "connect", connect_invocation)
    monkeypatch.setattr(mesh.UnixConnection, "getresponse", receive)
    assert runtime.handle("sentinel_flow", args)["status"] == expected
    state = "unknown_outcome" if expected == "unknown_outcome" else "failed"
    assert runtime.journal.get(op)["state"] == state
    assert [c["service_name"] for c in broker.calls] == (
        ["flow-list"] if failure == "connect" else ["flow-list", "flow-invoke"]
    )
    count = len(broker.requests)
    assert runtime.handle("sentinel_flow", args)["status"] == "conflict"
    assert len(broker.requests) == count
