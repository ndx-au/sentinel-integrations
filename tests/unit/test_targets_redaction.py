import json

import pytest

from ndx_sentinel.models import SentinelError
from ndx_sentinel.redaction import bounded, contains_canary
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.workspace import Workspace


@pytest.mark.parametrize(
    "origin",
    [
        "http://example.test",
        "http://localhost:8080",
        "http://192.0.2.1",
        "http://127.0.0.1/x",
        "http://user:password@127.0.0.1",
        "http://127.0.0.1?x=1",
        "https://127.0.0.1/#fragment",
    ],
)
def test_local_origin_confinement(origin):
    with pytest.raises(SentinelError):
        Target("personal", origin=origin)


def test_https_required_and_alias_only(tmp_path):
    with pytest.raises(SentinelError):
        Target("lab", mode="direct", origin="http://sentinel.example.test")
    registry = TargetRegistry(
        {"lab": Target("lab", mode="direct", origin="https://sentinel.example.test")}
    )
    with pytest.raises(SentinelError):
        registry.get("https://sentinel.example.test")
    config = tmp_path / "targets.yaml"
    config.write_text(
        "targets:\n  mesh:\n    mode: mesh\n    socket: /run/example.sock\n"
        "    identity: 'ndi:example012345678'\n"
    )
    assert TargetRegistry.load(config).get("mesh").mode == "mesh"


@pytest.mark.parametrize(
    "path",
    [
        "../escape",
        "/etc/passwd",
        "agent.quotes/../../escape",
        ".git/config",
        "other.quotes/fl/main.lua",
        "agent.quotes/.git/config",
        "agent.quotes/\\escape",
    ],
)
def test_workspace_paths(runtime, path):
    with pytest.raises(SentinelError):
        Workspace(runtime.targets().get("personal")).path(path)


def test_symlink_escape(runtime, tmp_path):
    ws = Workspace(runtime.targets().get("personal"))
    (ws.root / "agent.quotes").symlink_to(tmp_path)
    with pytest.raises(SentinelError):
        ws.path("agent.quotes/private.txt")


@pytest.mark.parametrize("field", ["personal", "isolation_verified", "rehearsal"])
def test_string_booleans_cannot_grant_authority(field):
    with pytest.raises(SentinelError, match="YAML booleans"):
        Target("personal", **{field: "false"})


@pytest.mark.parametrize(
    "value",
    [
        {"token": "hidden"},
        {"nested": [{"password": "hidden"}]},
        "Bearer abcdefghijklmnop",
        "CANARY_SECRET_supplier",
        "secret=hidden",
    ],
)
def test_redaction(value):
    result = bounded(value)
    assert "hidden" not in json.dumps(result)
    assert not contains_canary(result)


def test_known_credentials_bounded_nested_output_and_hook(runtime):
    data = {"ok": True, "data": ["x" * 9000] * 100}
    result = bounded(data)
    assert result["truncated"] and len(json.dumps(result)) < 24000
    assert "credential-value" not in json.dumps(
        bounded("credential-value", secrets=["credential-value"])
    )
    result = runtime.transform_tool_result(json.dumps({"data": "CANARY_SECRET_example"}))
    assert "CANARY_SECRET" not in result
