"""Authoritative consequences; model declarations never establish authority."""

from .targets import Target

READ_ACTIONS = {
    "list",
    "get",
    "health",
    "capabilities",
    "status",
    "diff",
    "log",
    "logs",
    "query",
    "inspect",
    "validate",
    "test",
    "audit",
    "refs",
    "reconcile",
    "operation",
}


def classify(tool: str, args: dict, *, verified_flow: bool = False) -> str:
    action = args["action"]
    if tool == "target" or action in {"health", "capabilities"}:
        return "C0"
    if tool == "proposal":
        return "C1" if action in {"list", "get"} else "C2"
    if action in {"drop", "delete", "enable", "activate", "stop"}:
        return "C3"
    if tool == "source" and action in {"write", "create"}:
        return "C3"  # Source writes may activate watchers or introduce arbitrary code.
    if tool == "flow" and action in {"run", "rehearse"}:
        return "C2" if verified_flow else "C3"
    if tool == "trigger" and action == "create" and args.get("kind") == "webhook":
        return "C3"
    if action in READ_ACTIONS:
        return "C1"
    return "C2"


def authorize(target: Target, consequence: str, operation: str, kit: str = "") -> str:
    if consequence in {"C0", "C1"}:
        return "allow"
    if kit and not target.owns(kit):
        return "denied"
    if operation in {"proposal.apply", "proposal.cancel"}:
        return "allow"
    if consequence == "C3" or target.environment == "production":
        return "approval_required"
    if target.personal and operation == "sre.init":
        return "allow"
    if (
        target.personal
        and target.isolation_verified
        and target.environment == "development"
        and (not kit or target.owns(kit))
    ):
        return "allow"
    if target.environment == "lab" and operation in target.grants:
        return "allow"
    return "approval_required"
