"""Twelve closed action schemas, also enforced inside every tool handler."""

from __future__ import annotations

from .models import SentinelError


def obj(properties, required=()):
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


def string(**kwargs):
    return {"type": "string", "minLength": 1, "maxLength": 256, **kwargs}


def array(items, maximum=100):
    return {"type": "array", "items": items, "maxItems": maximum}


ID = string(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
KIT = string(pattern=r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
VALUE = {"type": ["string", "number", "boolean", "null"], "maxLength": 2000}
COLUMN = obj(
    {
        "name": ID,
        "type": string(enum=["integer", "text", "real", "datetime"]),
        "primary_key": {"type": "boolean"},
        "required": {"type": "boolean"},
    },
    ("name", "type"),
)
RECORD = array(obj({"column": ID, "value": VALUE}, ("column", "value")), 32)
FILTER = obj(
    {"column": ID, "op": string(enum=["eq", "ne", "lt", "lte", "gt", "gte"]), "value": VALUE},
    ("column", "op", "value"),
)

# Each entry is (required field names, additional fields). No schema accepts authority claims.
SURFACE = {
    "target": {"list": ((), {}), "capabilities": ((), {})},
    "sre": {a: ((), {}) for a in ("init", "health", "status", "start", "stop", "reload")},
    "kit": {
        "list": ((), {}),
        "scaffold": (("kit",), {"kit": KIT}),
        "reload": (("kit",), {"kit": KIT, "revision": string()}),
    },
    "source": {
        "create": (
            ("kit", "name", "text"),
            {
                "kit": KIT,
                "name": ID,
                "text": string(maxLength=65536),
                "test_yaml": string(maxLength=65536),
            },
        ),
        "get": (("path",), {"path": string()}),
        "write": (
            ("path", "text", "etag"),
            {"path": string(), "text": string(maxLength=65536), "etag": string()},
        ),
    },
    "test": {a: ((), {}) for a in ("validate", "test", "audit")},
    "flow": {
        "list": ((), {}),
        "get": (("kit", "name"), {"kit": KIT, "name": ID}),
        "summary": (("kit", "name", "store"), {"kit": KIT, "name": ID, "store": ID}),
        "run": (("kit", "name"), {"kit": KIT, "name": ID}),
        "rehearse": (("target", "kit", "name"), {"kit": KIT, "name": ID}),
    },
    "execution": {
        "operation": (("operation_id",), {}),
        "list": ((), {}),
        "get": (("execution_id",), {"execution_id": string()}),
        "logs": (("execution_id",), {"execution_id": string()}),
        "reconcile": (("operation_id",), {}),
    },
    "trigger": {
        "list": ((), {}),
        "create": (
            ("kit", "name", "kind", "flow", "schedule"),
            {
                "kit": KIT,
                "name": ID,
                "kind": string(enum=["cron", "event", "webhook"]),
                "flow": ID,
                "schedule": string(),
            },
        ),
        "activate": (("kit", "name"), {"kit": KIT, "name": ID}),
        **{a: (("trigger_id",), {"trigger_id": string()}) for a in ("disable", "enable", "delete")},
    },
    "store": {
        "create": (
            ("kit", "name", "columns"),
            {"kit": KIT, "name": ID, "columns": {**array(COLUMN, 32), "minItems": 1}},
        ),
        "form": (("kit", "name", "store"), {"kit": KIT, "name": ID, "store": ID}),
        "fcms": (
            ("kit", "name", "text"),
            {"kit": KIT, "name": ID, "text": string(maxLength=65536)},
        ),
        "insert": (("kit", "name", "values"), {"kit": KIT, "name": ID, "values": RECORD}),
        "query": (
            ("kit", "name"),
            {
                "kit": KIT,
                "name": ID,
                "projection": array(ID, 32),
                "filters": array(FILTER, 32),
                "order_by": ID,
                "descending": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        ),
        **{a: (("kit", "name"), {"kit": KIT, "name": ID}) for a in ("init", "drop")},
    },
    "secret": {"refs": ((), {}), "list": ((), {})},
    "git": {
        **{a: ((), {}) for a in ("status", "diff", "log")},
        "add": (("paths",), {"paths": {**array(string(), 50), "minItems": 1}}),
        "commit": (
            ("paths", "message"),
            {"paths": {**array(string(), 50), "minItems": 1}, "message": string(maxLength=1000)},
        ),
    },
    "proposal": {
        "list": ((), {"limit": {"type": "integer", "minimum": 1, "maximum": 200}}),
        "get": (("proposal_id",), {"proposal_id": string()}),
        "apply": (("proposal_id",), {"proposal_id": string()}),
        "cancel": (("proposal_id",), {"proposal_id": string()}),
    },
}


for action in ("run", "rehearse"):
    SURFACE["flow"][action][1].update(
        input={"type": "object", "additionalProperties": VALUE},
        revision=string(),
        causation_id=string(),
    )


def branch(action, required, fields):
    return obj(
        {
            "action": {"type": "string", "enum": [action]},
            "target": ID,
            "operation_id": string(),
            **fields,
        },
        ("action", *required),
    )


SCHEMAS = {
    "sentinel_" + name: {
        "name": "sentinel_" + name,
        "description": f"Native NDX Sentinel {name} operations on an operator-configured alias. "
        "Use returned operation_id to retry after human approval; never self-approve.",
        "parameters": {
            **obj(
                {
                    "action": {"type": "string", "enum": list(actions)},
                    "target": ID,
                    "operation_id": string(),
                    **{k: v for _, fields in actions.values() for k, v in fields.items()},
                },
                ("action",),
            ),
            "oneOf": [branch(a, *shape) for a, shape in actions.items()],
        },
    }
    for name, actions in SURFACE.items()
}


def validate_schema(schema, value):
    """Closed-schema validation without trusting the model or a hook's invocation."""
    import math
    import re

    types = schema.get("type", [])
    types = [types] if isinstance(types, str) else types
    valid_type = {
        "object": isinstance(value, dict),
        "array": isinstance(value, list),
        "string": isinstance(value, str),
        "boolean": type(value) is bool,
        "number": (type(value) is int and abs(value) <= 2**53)
        or (type(value) is float and math.isfinite(value)),
        "integer": type(value) is int and abs(value) <= 2**53,
        "null": value is None,
    }
    if types and not any(valid_type[t] for t in types):
        raise SentinelError("denied", "Invalid argument type")
    if "enum" in schema and value not in schema["enum"]:
        raise SentinelError("denied", "Unknown action or argument value")
    if type(value) in {int, float} and not (
        schema.get("minimum", float("-inf")) <= value <= schema.get("maximum", float("inf"))
    ):
        raise SentinelError("denied", "Number is outside allowed bounds")
    if isinstance(value, dict):
        if "properties" not in schema:
            if len(value) > 100 or set(value) & {"operator", "approval", "approval_id"}:
                raise SentinelError("denied", "Invalid flow input")
            for key, item in value.items():
                validate_schema(string(), key)
                validate_schema(schema["additionalProperties"], item)
            return
        props = schema["properties"]
        if set(value) - set(props) or set(schema.get("required", ())) - set(value):
            raise SentinelError("denied", "Unknown or missing arguments")
        for key, item in value.items():
            validate_schema(props[key], item)
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 100):
            raise SentinelError("denied", "Invalid array length")
        for item in value:
            validate_schema(schema["items"], item)
    if isinstance(value, str):
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 65536):
            raise SentinelError("denied", "Invalid string length")
        if schema.get("pattern") and not re.fullmatch(schema["pattern"], value):
            raise SentinelError("denied", "Invalid identifier or target")


def validate(tool: str, args: dict):
    if tool not in SCHEMAS or not isinstance(args, dict):
        raise SentinelError("denied", "Unknown tool or argument shape")
    name = tool.removeprefix("sentinel_")
    action = args.get("action")
    if not isinstance(action, str) or action not in SURFACE[name]:
        raise SentinelError("denied", "Unknown action")
    validate_schema(branch(action, *SURFACE[name][action]), args)
