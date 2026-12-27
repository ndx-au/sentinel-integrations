"""Real native validation/test gate that does not require a network listener."""

import os
import shutil
from pathlib import Path

import pytest

from ndx_sentinel.authoring import Authoring
from ndx_sentinel.models import SentinelError
from ndx_sentinel.stores import Stores
from ndx_sentinel.targets import Target
from ndx_sentinel.workspace import Workspace


def test_generated_assets_pass_native_cli_and_bad_controls_fail(tmp_path, monkeypatch):
    binary = os.environ.get("SENTINEL_BINARY") or shutil.which("sndev") or shutil.which("snlitedev")
    if not binary or not Path(binary).is_file():
        if os.environ.get("NDX_SENTINEL_LIVE") == "1":
            pytest.fail("Required NDX Sentinel binary unavailable")
        pytest.skip("Set SENTINEL_BINARY to sndev or snlitedev")
    target = Target(
        "personal",
        root=str(tmp_path / "native-sre"),
        binary=str(Path(binary).resolve()),
        personal=True,
        credential_env="NDX_NATIVE_TEST_TOKEN",
    )
    monkeypatch.setenv("NDX_NATIVE_TEST_TOKEN", "")
    ws = Workspace(target)
    ws.bootstrap()
    assert ws.personal_owned()
    author = Authoring(ws)
    author.scaffold("agent.quotes")
    stores = Stores(author)
    stores.create(
        "agent.quotes",
        "quotes",
        [
            {"name": "id", "type": "integer", "primary_key": True},
            {"name": "supplier", "type": "text", "required": True},
            {"name": "amount", "type": "real"},
        ],
    )
    stores.form("agent.quotes", "intake", "quotes")
    author.summary("agent.quotes", "summary", "quotes")
    assert ws.cli("validate")["returncode"] == 0
    assert author.safe_workspace()
    assert ws.cli("test")["returncode"] == 0
    kit = ws.root / "agent.quotes"
    for relative, old, wrong, action, error in [
        ("fl/intake_submit.yaml", "type: event", "type: invalid", "validate", "trigger"),
        ("test/quotes_query.yaml", '["id"]', '["unknown"]', "test", "Unknown projection"),
        ("test/quotes_query.yaml", '"op": "eq"', '"op": "raw"', "test", "Invalid filter"),
        ("test/summary.yaml", "count: 2", "count: 999", "test", "999"),
        ("test/quotes_test.lua", "#tables == 1", "#tables == 999", "test", "test_schema"),
    ]:
        path = kit / relative
        original = path.read_text()
        assert old in original
        path.write_text(original.replace(old, wrong))
        assert not author.safe_workspace()
        with pytest.raises(SentinelError, match=error):
            ws.cli(action)
        path.write_text(original)
    assert author.safe_workspace()
    assert ws.cli("validate")["returncode"] == 0
    assert ws.cli("test")["returncode"] == 0
