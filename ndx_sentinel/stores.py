"""Generate conventional sn.db access flows. Python never opens NDX Sentinel's databases."""

import json

import yaml

from .authoring import Authoring, render, sample_values
from .models import SentinelError
from .targets import identifier

SQL_TYPES = {"integer": "INTEGER", "text": "TEXT", "real": "REAL", "datetime": "TEXT"}


def statements(store, columns):
    declarations = []
    for col in columns:
        if col["type"] not in SQL_TYPES:
            raise SentinelError("denied", "Unsupported column type")
        declarations.append(
            f"[{col['name']}] "
            + SQL_TYPES[col["type"]]
            + (" PRIMARY KEY" if col.get("primary_key") else "")
            + (" NOT NULL" if col.get("required") else "")
        )
    fields = ", ".join(f"[{c['name']}]" for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    return {
        "schema": json.dumps(f"CREATE TABLE IF NOT EXISTS [{store}] ({', '.join(declarations)})"),
        "columns": fields,
        "insert": json.dumps(f"INSERT INTO [{store}] ({fields}) VALUES ({placeholders})"),
    }


def store_cases(name, columns):
    row = sample_values(columns)
    field = columns[0]["name"]
    init = {"run": f"{name}_init", "expect": {"result": {"ok": True}}}
    insert = {"run": f"{name}_insert", "input": row}
    operation = dict(row, _operation_id="fixture", _args_digest="synthetic")
    count = {"sql": f"SELECT COUNT(*) AS n FROM [{name}]", "expect_rows": [{"n": 1}]}
    schema = f"SELECT name FROM sqlite_master WHERE type = 'table' AND name = '{name}'"
    return {
        "init": [
            dict(
                init,
                expect={
                    "result": {"ok": True},
                    "db_query": {"sql": schema, "expect_rows": [{"name": name}]},
                },
            )
        ],
        "insert": [
            dict(insert, input=operation, expect={"result": {"ok": True, "duplicate": False}}),
            dict(
                insert,
                input=operation.copy(),
                expect={"result": {"ok": True, "duplicate": True}, "db_query": count},
            ),
            dict(
                insert,
                input=dict(operation, _args_digest="changed"),
                expect={"error": "db.error", "db_query": count.copy()},
            ),
            dict(
                insert,
                input=dict(sample_values(columns, 2), _operation_id="missing-digest"),
                expect={"error": "db.error", "db_query": count.copy()},
            ),
        ],
        "query": [
            insert,
            {
                "run": f"{name}_query",
                "input": {"limit": 1},
                "expect": {"result": {"rows": [row.copy()]}},
            },
            {
                "run": f"{name}_query",
                "input": {
                    "projection": json.dumps([field]),
                    "filters": json.dumps(
                        [{"column": field, "op": "eq", "value": "unmatched' OR 1=1 --"}]
                    ),
                },
                "expect": {"result": {"rows": []}},
            },
        ],
        "drop": [
            init,
            {
                "run": f"{name}_drop",
                "expect": {"result": {"ok": True}, "db_query": {"sql": schema, "expect_rows": []}},
            },
        ],
    }


class Stores:
    def __init__(self, authoring: Authoring):
        self.authoring = authoring

    def definition(self, kit, name):
        identifier(name)
        value = self.authoring.metadata().get("stores", {}).get(f"{kit}/{name}")
        if value is None:
            raise SentinelError("denied", "Unknown generated store")
        return value

    def create(self, kit: str, name: str, columns: list[dict]):
        identifier(name)
        if not columns or len(columns) > 32:
            raise SentinelError("denied", "Store requires 1–32 columns")
        names = [identifier(c["name"]) for c in columns]
        if len(names) != len(set(names)):
            raise SentinelError("denied", "Duplicate store column")
        if sum(bool(c.get("primary_key")) for c in columns) > 1:
            raise SentinelError("denied", "Only one primary key is supported")
        sql = statements(name, columns)
        values = []
        for c in columns:
            value = f'p["{c["name"]}"]'
            if c["type"] in {"integer", "real"}:
                value = f"tonumber({value})"
            # Parentheses force a single return even for the final vararg.
            values.append(f"(assert({value}, 'Missing or invalid field'))")
        for action, steps in store_cases(name, columns).items():
            source = render(
                f"sqlite/{action}.lua",
                store=name,
                values=", ".join(values),
                allowed_fields=", ".join(f"[{json.dumps(n)}] = true" for n in names),
                **sql,
            )
            self.authoring.flow(kit, f"{name}_{action}", source, steps)
        self.authoring.write_new(
            f"{kit}/test/{name}_test.lua",
            render(
                "sqlite/store_test.lua",
                schema=sql["schema"],
                store=name,
            ),
            trusted=True,
        )
        self.authoring.write_new(
            f"{kit}/yl/{name}_schema.yaml", yaml.safe_dump({"columns": columns})
        )
        meta = self.authoring.metadata()
        meta.setdefault("stores", {})[f"{kit}/{name}"] = columns
        self.authoring.save_metadata(meta)
        return {
            "store": name,
            "flows": [f"{name}_{a}" for a in ("init", "insert", "query")],
            "reload_required": True,
            "initialization_flow": f"{name}_init",
        }

    def form(self, kit: str, name: str, store: str):
        identifier(name)
        columns = self.definition(kit, store)
        fields = [
            {
                "name": c["name"],
                "type": "number" if c["type"] in {"integer", "real"} else "text",
                "required": bool(c.get("required")),
            }
            for c in columns
        ]
        form = {"name": name, "public": False, "fields": fields}
        self.authoring.write_new(f"{kit}/fm/{name}.yaml", yaml.safe_dump(form))
        namespace, kit_name = kit.split(".")
        source = render(
            "forms/submit.lua",
            values=", ".join(f'p["{c["name"]}"]' for c in columns),
            **statements(store, columns),
        )
        row = sample_values(columns)
        steps = [
            {
                "submit": name,
                "data": row,
                "expect": {
                    "result": {"ok": True},
                    "db_query": {"sql": f"SELECT * FROM [{store}]", "expect_rows": [row.copy()]},
                },
            }
        ]
        self.authoring.flow(
            kit,
            f"{name}_submit",
            source,
            steps,
            sidecar={"triggers": [{"type": "event", "topic": f"kf.{kit}.{name}"}]},
        )
        return {
            "form": f"/kt/{namespace}/{kit_name}/fm/{name}",
            "public": False,
            "reload_required": True,
        }

    def params(self, kit, name, values):
        columns = self.definition(kit, name)
        allowed = {c["name"] for c in columns}
        params = {}
        for value in values:
            if value["column"] not in allowed or value["column"] in params:
                raise SentinelError("denied", "Unknown or duplicate store field")
            params[value["column"]] = value["value"]
        if set(params) != allowed:
            raise SentinelError("denied", "Provide every store field, including its primary key")
        return params

    def query_params(self, kit, name, args):
        allowed = {c["name"] for c in self.definition(kit, name)}
        projection = args.get("projection", [])
        filters = args.get("filters", [])
        if (
            set(projection) - allowed
            or args.get("order_by", "") not in allowed | {""}
            or any(f["column"] not in allowed or f["value"] is None for f in filters)
        ):
            raise SentinelError("denied", "Query fields must belong to the generated schema")
        return {
            "projection": json.dumps(projection),
            "filters": json.dumps(filters),
            "order_by": args.get("order_by", ""),
            "descending": args.get("descending", False),
            "limit": args.get("limit", 50),
        }
