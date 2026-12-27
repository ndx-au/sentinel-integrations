import importlib.util
import json
import socket
from pathlib import Path

import pytest
import yaml

from ndx_sentinel.client import Client
from ndx_sentinel.models import SentinelError
from ndx_sentinel.targets import Target
from ndx_sentinel.tools import SCHEMAS, SURFACE, validate
from ndx_sentinel.transport import Response, checked
from ndx_sentinel.transport.http import LocalHttpTransport
from ndx_sentinel.transport.mesh import MeshTransport

ROOT = Path(__file__).resolve().parents[2]


class Context:
    def __init__(self):
        self.tools, self.commands, self.hooks, self.skills = {}, {}, {}, {}

    def register_tool(self, name, toolset, schema, handler, **kwargs):
        assert toolset == "sentinel"
        self.tools[name] = (schema, handler)

    def register_command(self, name, handler, description="", args_hint=""):
        self.commands[name] = handler

    def register_hook(self, hook_name, callback, *, hold_stream=False):
        self.hooks[hook_name] = callback

    def register_skill(self, name, path, description="", frontmatter=None):
        assert Path(path).is_file()
        self.skills["ndx-sentinel:" + name] = path

    def get_config(self, key, default=None):
        return default


def test_registration_zero_network_and_exact_counts(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("registration attempted network")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    spec = importlib.util.spec_from_file_location("qualification_plugin", ROOT / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ctx = Context()
    module.register(ctx)
    assert (len(ctx.tools), len(ctx.commands), len(ctx.hooks), len(ctx.skills)) == (12, 7, 3, 1)
    manifest = yaml.safe_load((ROOT / "plugin.yaml").read_text())
    assert set(manifest["provides_tools"]) == set(ctx.tools)
    assert set(manifest["provides_hooks"]) == set(ctx.hooks)
    assert not manifest["requires_env"]
    doctor = json.loads(ctx.commands["sentinel-doctor"](""))
    assert doctor["doctor"]["tools"] == 12
    assert doctor["status"] == "denied"  # No configured alias; no network.


@pytest.mark.parametrize("name", list(SCHEMAS))
def test_closed_discriminated_schema(name):
    schema = SCHEMAS[name]["parameters"]
    assert schema["additionalProperties"] is False
    assert len(schema["oneOf"]) == len(SURFACE[name.removeprefix("sentinel_")])
    for branch in schema["oneOf"]:
        assert branch["additionalProperties"] is False
        assert len(branch["properties"]["action"]["enum"]) == 1
    for extra in ("url", "shell", "sql", "approved", "credential", "origin"):
        with pytest.raises(SentinelError):
            validate(
                name,
                {"action": next(iter(SURFACE[name.removeprefix("sentinel_")])), extra: "escape"},
            )


def test_sentinel_proposal_closed_schema_and_reserved_keys():
    assert "sentinel_proposal" in SCHEMAS
    schema = SCHEMAS["sentinel_proposal"]["parameters"]
    assert schema["additionalProperties"] is False
    branches = {branch["properties"]["action"]["enum"][0]: branch for branch in schema["oneOf"]}
    assert set(branches) == {"list", "get", "apply", "cancel"}
    for branch in branches.values():
        assert branch["additionalProperties"] is False
        assert len(branch["properties"]["action"]["enum"]) == 1
    for reserved in ("approved", "operator", "principal"):
        with pytest.raises(SentinelError):
            validate("sentinel_proposal", {"action": "list", reserved: "forged"})


@pytest.mark.parametrize(
    "data",
    [
        {"ok": False},
        {"status": "FAILED"},
        {"err": "flow_failed"},
        {"error": "failed"},
    ],
)
def test_http_200_failure_protocol(data):
    with pytest.raises(SentinelError):
        checked(Response(200, data))


def test_mesh_raw_http_unsupported():
    with pytest.raises(SentinelError, match="Direct HTTP paths") as error:
        MeshTransport(
            Target("mesh", mode="mesh", socket="/run/example.sock", identity="ndi:example012345678")
        ).request("GET", "/hl")
    assert error.value.status == "unsupported"


def test_real_source_wire_shape_requires_etag_and_readback():
    class Wire:
        def __init__(self):
            self.calls = []
            self.value = {"src": "before", "etag": "old"}

        def request(self, method, path, payload=None, *, operation_id=None):
            if method == "PUT":
                assert operation_id == "op_source"
            self.calls.append((method, path, payload))
            if method == "PUT":
                self.value = {"src": payload["src"], "etag": "new"}
                return Response(200, {"ok": True, "etag": "new"})
            return Response(200, self.value)

    wire = Wire()
    client = Client(Target("personal"), transport=wire)
    with pytest.raises(SentinelError):
        client.source("agent.quotes/fl/summary.lua", text="after")
    with pytest.raises(SentinelError):
        client.source("agent.quotes/fl/summary.lua", text="after", etag="stale")
    assert not any(c[0] == "PUT" for c in wire.calls)
    result = client.source(
        "agent.quotes/fl/summary.lua", text="after", etag="old", operation_id="op_source"
    )
    assert result["ok"]
    assert wire.calls[-2] == (
        "PUT",
        "/src/agent.quotes/fl/summary.lua",
        {"src": "after", "etag": "old"},
    )


def test_transport_rejects_source_update_without_etag_before_connect():
    with pytest.raises(SentinelError) as error:
        LocalHttpTransport(Target("personal")).request(
            "PUT", "/src/agent.quotes/fl/a.lua", {"src": "new"}
        )
    assert error.value.status == "conflict"


def test_sse_bounded_and_decoded(monkeypatch):
    from io import BytesIO

    transport = LocalHttpTransport(Target("personal"))
    stream = BytesIO(b'data: {"msg":"first"}\n\ndata: {"msg":"second"}\n\n')
    stream.status = 200
    stream.getheader = lambda *args: "text/event-stream"

    class Conn:
        def close(self):
            pass

    monkeypatch.setattr(transport, "_open", lambda *args: (Conn(), stream))
    assert transport.stream("/ex/ex-1/lg", limit=1) == [{"msg": "first"}]


def test_execution_scope_checked_before_logs_are_opened():
    class Wire:
        def request(self, *args):
            return Response(200, {"id": "ex-other", "fid": "other-private:report"})

        def stream(self, *args):
            raise AssertionError("Out-of-scope stream was opened")

    with pytest.raises(SentinelError, match="configured namespaces"):
        Client(Target("personal"), Wire()).execution("ex-other", logs=True)


@pytest.mark.parametrize("limit", [0, 101, True, "100", 1e300])
def test_query_limits_enforced_by_handler_schema(limit):
    with pytest.raises(SentinelError):
        validate(
            "sentinel_store",
            {"action": "query", "kit": "agent.quotes", "name": "quotes", "limit": limit},
        )


def test_m7_manual_flow_receives_flat_input():
    class Wire:
        def request(self, method, path, payload):
            assert (method, path) == ("POST", "/v2/operations")
            assert payload["input"] == {"limit": 1} and payload["operation_id"] == "op_1"
            return Response(
                200,
                {
                    "ok": True,
                    "receipt": {},
                    "execution": {**payload, "execution_id": "ex_1", "result": {"rows": []}},
                },
            )

    data = Client(Target("personal"), Wire()).flow(
        "agent.quotes", "quotes_query", run=True, params={"limit": 1}, operation_id="op_1"
    )
    assert data["result"]["rows"] == []
