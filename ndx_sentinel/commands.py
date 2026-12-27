"""Native slash commands. Approval authority never comes from model tool arguments."""

from __future__ import annotations

import json

from .approvals import Approvals
from .host_adapter import COMMAND_REQUESTER
from .models import SentinelError

COMMANDS = {
    "sentinel": "[target]",
    "sentinel-doctor": "[target]",
    "sentinel-target": "list|use <alias>",
    "sentinel-init": "<target>",
    "sentinel-review": "<operation-id>",
    "sentinel-approve": "<operation-id> [operator-challenge]",
    "sentinel-deny": "<operation-id>",
}


def command(runtime, name):
    def handle(raw_args="", *, session_id="", session_key="", platform="", source=None):
        requester = session_key or session_id
        token = COMMAND_REQUESTER.set(requester)
        try:
            parts = raw_args.split()
            if name in {"sentinel", "sentinel-doctor"}:
                if len(parts) > 1:
                    raise SentinelError("denied", "Expected at most one configured target alias")
                args = {"action": "health", **({"target": parts[0]} if parts else {})}
                report = runtime.handle("sentinel_sre", args)
                if name == "sentinel-doctor":
                    report["doctor"] = {
                        "tools": 11,
                        "commands": 7,
                        "hooks": 3,
                        "skill": "ndx-sentinel:crystallize",
                        "mesh_operations": "unsupported",
                    }
                    target = runtime.targets().targets.get(report["target"])
                    if target and target.mode != "mesh" and report["ok"]:
                        client = runtime.client_factory(target)
                        report["doctor"].update(
                            identity=client.identity(),
                            capabilities=client.capabilities(),
                            diagnostics=client.request("GET", "/v2/diagnostics"),
                        )
                    if target and target.mode == "mesh":
                        doctor = report["doctor"]
                        doctor["mesh_operations"] = "available" if report["ok"] else "unavailable"
                        if report["ok"]:
                            for key in ("identity", "generation"):
                                doctor[key] = report["data"].get(key)
                return json.dumps(runtime.clean(report))
            if name == "sentinel-target":
                if parts == ["list"] or not parts:
                    return json.dumps(runtime.handle("sentinel_target", {"action": "list"}))
                if len(parts) != 2 or parts[0] != "use" or not requester:
                    raise SentinelError("denied", "Use: /sentinel-target list|use <alias>")
                target = runtime.targets().get(parts[1])
                runtime.defaults[requester] = target.alias
                return json.dumps({"ok": True, "target": target.alias})
            if name == "sentinel-init":
                if len(parts) != 1:
                    raise SentinelError(
                        "denied", "Use: /sentinel-init <configured-personal-target>"
                    )
                return json.dumps(
                    runtime.handle("sentinel_sre", {"action": "init", "target": parts[0]})
                )
            operator = name == "sentinel-approve" and len(parts) == 2
            if not operator and len(parts) != 1:
                raise SentinelError(
                    "denied", "Expected operation ID and optional operator challenge"
                )
            row = runtime.journal.get(parts[0])
            if (
                not requester
                or "class" not in row
                or (not operator and row["requester"] != requester)
                or runtime.host.is_delegated()
                or row.get("profile") != runtime.profile_id()
            ):
                raise SentinelError("denied", "Operation belongs to a different requester")
            if name == "sentinel-review":
                result = {"ok": True, "data": row}
                if platform != "cli" and row["state"] == "planned" and "class" in row:
                    result["challenge"] = Approvals(runtime.journal).challenge(row)
                return json.dumps(runtime.clean(result))
            if operator:
                with runtime.journal.connect() as db:
                    match = db.execute(
                        "SELECT 1 FROM reviews WHERE id=? AND challenge=? AND deadline>unixepoch()",
                        (row["id"], parts[1]),
                    ).fetchone()
                if not match:
                    raise SentinelError("denied", "Invalid or expired operator challenge")
            principal = runtime.host.verify_human(
                runtime,
                requester=requester,
                platform=platform,
                source=source,
                review=row,
                operator=operator,
                action=name.removeprefix("sentinel-"),
            )
            approvals = Approvals(runtime.journal)
            if name == "sentinel-approve":
                approvals.approve(parts[0], principal, code=parts[1] if operator else None)
            else:
                approvals.deny(parts[0], principal)
            return json.dumps({"ok": True, "operation_id": parts[0], "dispatched": False})
        except (SentinelError, OSError, ValueError, TypeError, KeyError) as exc:
            return json.dumps(
                runtime.clean(
                    {
                        "ok": False,
                        "status": getattr(exc, "status", "failed"),
                        "warnings": [
                            str(exc)
                            if isinstance(exc, SentinelError)
                            else "Command configuration unavailable"
                        ],
                    }
                )
            )
        finally:
            COMMAND_REQUESTER.reset(token)

    return handle
