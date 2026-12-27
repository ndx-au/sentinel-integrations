import hashlib
from pathlib import Path

import pytest
import yaml

from ndx_sentinel.authoring import Authoring
from ndx_sentinel.models import SentinelError
from ndx_sentinel.stores import Stores
from ndx_sentinel.workspace import Workspace

COLUMNS = [
    {"name": "id", "type": "integer", "primary_key": True},
    {"name": "supplier", "type": "text", "required": True},
    {"name": "amount", "type": "real", "required": True},
]


@pytest.fixture
def authored(runtime):
    ws = Workspace(runtime.targets().get("personal"))
    kit = ws.root / "agent.quotes"
    kit.mkdir()
    (kit / "kit.yaml").write_text("name: quotes\nnamespace: agent\nkit-name: quotes\n")
    authoring = Authoring(ws)
    store = Stores(authoring)
    store.create("agent.quotes", "quotes", COLUMNS)
    return authoring, store


def test_native_assets_and_parameter_binding(authored):
    authoring, store = authored
    root = authoring.ws.root / "agent.quotes"
    source = (root / "fl/quotes_insert.lua").read_text()
    assert "VALUES (?, ?, ?)" in source
    assert "sn.db.transaction" in source and "ctx.input" in source
    assert 'tonumber(p["amount"])' in source
    assert authoring.verified("agent.quotes", "quotes_insert")
    assert not authoring.verified("agent.quotes", "quotes_drop")
    assert authoring.safe_workspace()
    manifest = (root / "kit.yaml").read_bytes()
    store.form("agent.quotes", "intake", "quotes")
    assert yaml.safe_load((root / "fm/intake.yaml").read_text())["public"] is False
    source = (root / "fl/intake_submit.lua").read_text()
    assert "local p = ctx.input" in source
    assert (root / "kit.yaml").read_bytes() == manifest
    assert yaml.safe_load((root / "fl/intake_submit.yaml").read_text()) == {
        "triggers": [{"type": "event", "topic": "kf.agent.quotes.intake"}]
    }
    step = yaml.safe_load((root / "test/intake_submit.yaml").read_text())["steps"][0]
    assert step["submit"] == "intake"
    assert step["expect"]["db_query"]["expect_rows"] == [step["data"]]
    authoring.summary("agent.quotes", "summary", "quotes")
    authoring.content("agent.quotes", "notes", "Synthetic supplier notes")
    assert (root / "ct/notes.md").is_file()
    assert authoring.safe_workspace()
    assert len(list((root / "fl").glob("*.lua"))) == 6
    for flow in (root / "fl").glob("*.lua"):
        assert flow.read_text().startswith("return function(ctx)")
        assert flow.with_suffix(".lua.md").is_file()
        case = root / "test" / (flow.stem + ".yaml")
        assert yaml.safe_load(case.read_text())["steps"]
        assert "DROP TABLE" not in case.read_text()
    assert (root / "test/quotes_test.lua").is_file()


@pytest.mark.parametrize(
    "asset",
    [
        "fl/intake_submit.yaml",
        "test/intake_submit.yaml",
        "test/quotes_test.lua",
        "fl/quotes_query.lua",
        "lib/helper.lua",
    ],
)
def test_exact_asset_bytes_and_missing_files(authored, asset):
    authoring, store = authored
    store.form("agent.quotes", "intake", "quotes")
    authoring.write_new("agent.quotes/lib/helper.lua", "return {}\n", trusted=True)
    relative = "agent.quotes/" + asset
    path = authoring.ws.root / relative
    data = path.read_bytes()
    assert authoring.metadata()["flows"][relative] == hashlib.sha256(data).hexdigest()
    assert authoring.safe_workspace()
    path.write_bytes(data.replace(b"\n", b"\r\n"))
    assert not authoring.safe_workspace()
    path.unlink()
    assert not authoring.safe_workspace()


@pytest.mark.parametrize("asset", ["fl/quotes_drop.yaml", "test/extra.yaml", "lib/extra.lua"])
def test_untracked_assets_fail_closed(authored, asset):
    authoring, _ = authored
    authoring.write_new("agent.quotes/" + asset, "unknown")
    assert not authoring.safe_workspace()


def test_generated_flow_tamper_is_not_trusted(authored):
    authoring, _ = authored
    path = authoring.ws.root / "agent.quotes/fl/quotes_insert.lua"
    path.write_text(path.read_text() + "\n-- changed")
    assert not authoring.verified("agent.quotes", "quotes_insert")
    assert not authoring.safe_workspace()


def test_cron_stays_inactive(authored):
    authoring, _ = authored
    result = authoring.stage_trigger("agent.quotes", "weekly", "cron", "summary", "0 9 * * 1")
    assert result["active"] is False
    assert not (authoring.ws.root / "sentinel.yaml").exists()
    proposal = yaml.safe_load((authoring.ws.root / "agent.quotes/yl/weekly.yaml").read_text())
    assert proposal["proposal"] == {
        "flow": "agent-quotes:summary",
        "type": "cron",
        "schedule": "0 9 * * 1",
    }


@pytest.mark.parametrize(
    "columns",
    [
        [{"name": "bad;drop", "type": "text"}],
        [{"name": "good", "type": "raw_sql"}],
        [{"name": "id", "type": "integer"}, {"name": "id", "type": "text"}],
        [],
    ],
)
def test_schema_rejects_sql_or_invalid_columns(authored, columns):
    _, store = authored
    with pytest.raises(SentinelError):
        store.create("agent.quotes", "other", columns)


def test_store_values_are_not_sql(authored):
    _, store = authored
    value = "supplier'); DROP TABLE quotes; --"
    assert (
        store.params(
            "agent.quotes",
            "quotes",
            [
                {"column": "id", "value": 1},
                {"column": "supplier", "value": value},
                {"column": "amount", "value": 25},
            ],
        )["supplier"]
        == value
    )
    with pytest.raises(SentinelError):
        store.params("agent.quotes", "quotes", [{"column": "raw_sql", "value": "SELECT 1"}])


def test_native_templates_have_no_plugin_runtime_dependency():
    templates = Path(__file__).resolve().parents[2] / "ndx_sentinel/templates"
    for file in templates.rglob("*.lua"):
        text = file.read_text()
        for legacy in (
            "ndx_sentinel",
            "load(",
            "sn.test.",
            "ctx.data",
            "ctx.log",
            "setup(",
            "main(",
            "cleanup(",
            "query_one(",
            "sn.json.dec(",
        ):
            assert legacy not in text


def test_query_dsl_rejects_unknown_fields_and_preserves_bound_values(authored):
    _, stores = authored
    value = "supplier' OR 1=1 --"
    result = stores.query_params(
        "agent.quotes",
        "quotes",
        {
            "projection": ["supplier"],
            "filters": [{"column": "supplier", "op": "eq", "value": value}],
            "order_by": "amount",
            "limit": 1,
        },
    )
    assert value in result["filters"]
    for args in ({"projection": ["raw_sql"]}, {"order_by": "amount; DROP TABLE quotes"}):
        with pytest.raises(SentinelError):
            stores.query_params("agent.quotes", "quotes", args)
