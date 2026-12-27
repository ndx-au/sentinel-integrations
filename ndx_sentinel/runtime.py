"""Handler-level authorization, durable dispatch and native runtime composition."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from collections import deque
from dataclasses import replace
from pathlib import Path

import yaml

from . import control
from .approvals import Approvals
from .authoring import Authoring
from .host_adapter import HostContext
from .journal import Journal
from .models import Result, SentinelError, digest
from .policy import authorize, classify
from .profile import ClientPool, CredentialProvider
from .redaction import bounded
from .stores import Stores
from .targets import TargetRegistry, identifier
from .tools import validate
from .workspace import Workspace


class ProfileRuntime:
    def __init__(
        self,
        registry=None,
        *,
        state_dir=None,
        ctx=None,
        requester=None,
        human_verifier=None,
        client_factory=None,
    ):
        self.registry = registry
        self.ctx = ctx
        self.state_dir = state_dir
        self.host = HostContext(ctx, requester)
        self.credentials = CredentialProvider()
        self.workspaces = {}
        self.human_verifier = human_verifier
        self.client_factory = client_factory or ClientPool(self.credentials)
        self.defaults = {}
        self.observations = deque(maxlen=100)
        self.lock = threading.RLock()
        self._journal = None

    def config(self, key, default=None):
        return self.ctx.get_config(key, default) if self.ctx else default

    def targets(self):
        if self.registry is not None:
            return self.registry
        path = self.config("targets_file")
        return TargetRegistry.load(Path(path)) if path else TargetRegistry()

    @property
    def journal(self):
        if self._journal is None:
            directory = self.state_dir or self.config("state_dir")
            if not directory:
                raise SentinelError("unavailable", "Operator must configure a private state_dir")
            self._journal = Journal(Path(directory) / "operations.sqlite3")
        return self._journal

    def requester(self):
        return self.host.session_id()

    def profile_id(self):
        return self.host.profile_id() or digest(str(self.journal.path.resolve()))

    def secret_values(self):
        try:
            return list(self.credentials.tokens.values()) + [
                os.environ.get(key, "")
                for target in self.targets().targets.values()
                for key in (target.credential_env, target.signing_key_env, target.approval_key_env)
                if key
            ]
        except (OSError, ValueError, TypeError, SentinelError):
            return []

    def clean(self, result):
        return bounded(result, secrets=self.secret_values())

    def handler(self, name):
        def handle(args, **_context):
            return json.dumps(self.handle(name, args))

        return handle

    def handle(self, name, args):
        with self.lock:
            return self._handle(name, args)

    def _handle(self, name, args):
        result = Result(operation=name)
        row = None
        claimed = False
        try:
            validate(name, args)
            tool = name.removeprefix("sentinel_")
            action = args["action"]
            operation = f"{tool}.{action}"
            result.operation = operation
            requester = self.requester()
            if tool == "target" and action == "list":
                result.data = [
                    {"alias": t.alias, "mode": t.mode, "environment": t.environment}
                    for t in self.targets().targets.values()
                ]
                return self.clean(result.to_dict())
            alias = args.get("target") or self.defaults.get(requester, "personal")
            result.target = alias
            target = self.targets().get(alias)
            if target.mode == "mesh":
                if operation == "flow.rehearse":
                    raise SentinelError("denied", "Rehearsal requires personal local development")
                if operation not in {
                    "target.capabilities",
                    "secret.refs",
                    "sre.health",
                    "kit.list",
                    "flow.list",
                    "flow.get",
                    "flow.run",
                    "execution.get",
                    "execution.reconcile",
                }:
                    raise SentinelError("unsupported", "Operation unavailable over NDX-IP mesh")
            if (
                tool == "trigger"
                and action != "list"
                and self.client_factory(target).capabilities().get("triggers.dynamic") is not True
            ):
                raise SentinelError(
                    "unsupported",
                    "UNSUPPORTED Dynamic schedules are unavailable on this target. "
                    "Use form events or kit sidecars.",
                )
            ws = None
            if target.root and target.mode == "local":
                if target.revision not in self.workspaces:
                    self.workspaces[target.revision] = Workspace(target, self.credentials)
                ws = self.workspaces[target.revision]
            authoring = Authoring(ws) if ws else None
            verified = bool(
                authoring
                and args.get("kit")
                and args.get("name")
                and authoring.verified(args["kit"], args["name"])
            )
            consequence = classify(tool, args, verified_flow=verified)
            if ((tool == "test" and action == "test") or action in {"start", "reload"}) and not (
                authoring and authoring.safe_workspace() and target.isolation_verified
            ):
                consequence = "C3"
            if tool == "store" and action in {"query", "insert", "init", "drop"}:
                if not authoring or not authoring.verified(args["kit"], f"{args['name']}_{action}"):
                    if action != "drop":
                        consequence = "C3"
            if target.environment == "production" and consequence == "C2":
                consequence = "C3"
            result.consequence = consequence
            revision = ws.revision() if ws else target.revision
            result.revision = revision
            clean_args = {k: v for k, v in args.items() if k not in {"operation_id", "target"}}
            authority = target
            if target.personal and operation != "sre.init" and not (ws and ws.personal_owned()):
                authority = replace(target, personal=False)
            decision = authorize(authority, consequence, operation, args.get("kit", ""))
            if decision == "denied":
                raise SentinelError("denied", "Operation exceeds configured namespace")
            invocation = operation in {
                "flow.run",
                "flow.rehearse",
                "store.init",
                "store.insert",
                "store.query",
                "store.drop",
            }
            mutation = consequence in {"C2", "C3"} or invocation
            if mutation and (not requester or self.host.is_delegated()):
                raise SentinelError("denied", "Mutations require a host-bound requester session")
            # Read operations may work before writable state has been configured.
            request = approval = None
            if mutation:
                if args.get("operation_id"):
                    row = self.journal.get(args["operation_id"])
                    if "class" not in row:
                        raise SentinelError("denied", "No frozen intent. Start a new review.")
                    if (
                        row["requester"] != requester
                        or row["target"] != alias
                        or row["operation"] != operation
                        or row["digest"] != digest(clean_args)
                        or row["revision"] != revision
                    ):
                        raise SentinelError(
                            "conflict",
                            "INTENT_CONFLICT Operation arguments, target or revision changed",
                        )
                    result.operation_id = row["id"]
                    if row["state"] != "planned":
                        raise SentinelError(
                            "conflict",
                            "Operation already dispatched or resolved; "
                            "inspect its execution instead of repeating it",
                        )
                else:
                    row = self.journal.plan(requester, alias, operation, clean_args, revision)
                    result.operation_id = row["id"]
                intent_digest = digest(
                    [row["id"], requester, alias, revision, consequence, clean_args]
                )
                if invocation and target.mode != "mesh":
                    request = self.prepare(args, tool, authoring, row["id"], consequence)
                    if consequence == "C3":
                        intent_digest = control.intent(
                            self.client_factory(target).identity(), request
                        )
                row = self.journal.freeze(row, intent_digest, consequence, self.profile_id())
                if decision == "approval_required":
                    accepted = Approvals(self.journal).consume(
                        row,
                        requester=requester,
                        target=alias,
                        digest=digest(clean_args),
                        revision=revision,
                    )
                    if request and consequence == "C3":
                        claimed = True
                        approval = control.sign(target, row, accepted)
                else:
                    self.journal.transition(row["id"], "authorized")
                claimed = True
                if (ws.revision() if ws else target.revision) != revision:
                    raise SentinelError("conflict", "Source revision changed before dispatch")
                self.journal.transition(row["id"], "dispatched")
            result.data = self.dispatch(
                tool,
                action,
                args,
                target,
                ws,
                authoring,
                requester,
                operation_id=row["id"] if row else None,
                request=request,
                approval=approval,
            )
            if (
                isinstance(result.data, dict)
                and "id" in result.data
                and (tool == "flow" or tool == "store")
            ):
                result.execution_id = result.data["id"]
                if str(result.data.get("status", "")).lower() in {"queued", "running", "pending"}:
                    result.status = "pending"
            if row:
                if result.status == "pending":
                    with self.journal.connect() as db:
                        db.execute(
                            "UPDATE operations SET execution_id=? WHERE id=?",
                            (result.execution_id, row["id"]),
                        )
                else:
                    self.journal.transition(
                        row["id"], "confirmed", execution_id=result.execution_id
                    )
        except SentinelError as exc:
            result.ok = False
            result.status = exc.status
            result.error_code = {
                "approval_required": "APPROVAL_REQUIRED",
                "unknown_outcome": "OUTCOME_UNCERTAIN",
                "unsupported": "UNSUPPORTED",
                "denied": "DENIED",
                "stale_authority": "STALE_AUTHORITY",
            }.get(exc.status)
            if str(exc).startswith("INTENT_CONFLICT"):
                result.error_code = "INTENT_CONFLICT"
            result.warnings = [str(exc)]
            if row and claimed:
                state = self.journal.get(row["id"])["state"]
                if state in {"authorized", "dispatched"}:
                    self.journal.transition(
                        row["id"],
                        "unknown_outcome"
                        if exc.status == "unknown_outcome" and state == "dispatched"
                        else "failed",
                    )
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
            result.ok = False
            result.status = "unavailable"
            result.warnings = [f"Local configuration or runtime error ({type(exc).__name__})"]
            if row and claimed and self.journal.get(row["id"])["state"] == "authorized":
                self.journal.transition(row["id"], "failed")
            if row and claimed and self.journal.get(row["id"])["state"] == "dispatched":
                self.journal.transition(row["id"], "unknown_outcome")
                result.status = "unknown_outcome"
                result.error_code = "OUTCOME_UNCERTAIN"
        return self.clean(result.to_dict())

    def prepare(self, args, tool, authoring, operation_id, consequence):
        kit, name, action = args["kit"], args["name"], args["action"]
        params = args.get("input", {})
        if tool == "store":
            store = Stores(self.require(authoring))
            store.definition(kit, name)
            if action == "insert":
                params = store.params(kit, name, args["values"])
                params.update(
                    _operation_id=operation_id,
                    _args_digest=digest(
                        {k: v for k, v in args.items() if k not in {"target", "operation_id"}}
                    ),
                )
            if action == "query":
                params = store.query_params(kit, name, args)
            name = f"{name}_{action}"
        return control.operation(
            operation_id,
            kit,
            name,
            params,
            consequence,
            args.get("revision"),
            args.get("causation_id"),
        )

    def dispatch(
        self,
        tool,
        action,
        args,
        target,
        ws,
        authoring,
        requester,
        *,
        operation_id=None,
        request=None,
        approval=None,
    ):
        client = self.client_factory(target)
        kit = args.get("kit", "")
        name = args.get("name", "")
        if tool == "target" and target.mode != "mesh":
            return {**client.capabilities(), "identity": client.identity(), "live_probe": True}
        if tool == "target":
            return {
                "transport": target.mode,
                "mesh_operations": target.mode == "mesh",
                "live_probe": False,
                "isolation_verified": target.isolation_verified,
            }
        if tool == "secret":
            if action == "list":
                data = client.request("GET", "/sc")
                return {
                    "refs": [
                        entry["name"]
                        for entry in data.get("secrets", [])
                        if entry.get("name") in target.secret_refs
                    ]
                }
            return {"refs": list(target.secret_refs), "values_exposed": False}
        if tool == "sre":
            if action == "health":
                return client.health()
            if not ws:
                raise SentinelError("unsupported", "SRE lifecycle requires a local workspace")
            return ws.bootstrap() if action == "init" else ws.cli(action)
        if tool == "kit":
            if action == "list":
                return client.catalog("kit")
            if action == "reload":
                if not target.owns(kit):
                    raise SentinelError("denied", "Unowned kit")
                ns, kn = kit.split(".")
                return client.mutate("POST", f"/hl/kt/{ns}/{kn}/rl", {}, operation_id)
            return self.require(authoring).scaffold(kit)
        if tool == "source":
            if action == "create":
                self.require(authoring).write_new(f"{kit}/fl/{name}.lua", args["text"])
                if args.get("test_yaml"):
                    authoring.write_new(f"{kit}/test/{name}.yaml", args["test_yaml"])
                return {"path": f"{kit}/fl/{name}.lua", "reload_required": True}
            self.require(ws).path(args["path"])
            return client.source(
                args["path"],
                text=args.get("text"),
                etag=args.get("etag"),
                operation_id=operation_id,
            )
        if tool == "test":
            return self.require(ws).cli(action)
        if tool == "flow":
            if action == "list":
                return client.catalog("flow")
            if action == "summary":
                return self.require(authoring).summary(kit, name, args["store"])
            if action == "rehearse" and not (
                target.rehearsal
                and target.isolation_verified
                and target.environment == "development"
                and ws
                and ws.personal_owned()
            ):
                raise SentinelError(
                    "denied",
                    "Rehearsal requires a dedicated operator-configured "
                    "isolated development target marked rehearsal",
                )
            return client.flow(
                kit,
                name,
                run=action in {"run", "rehearse"},
                operation_id=operation_id,
                params=args.get("input"),
                request=request,
                approval=approval,
            )
        if tool == "execution":
            if action == "list":
                return client.catalog("execution")
            if action == "operation":
                return client.operation(args["operation_id"])
            if action == "reconcile":
                row = self.journal.get(args["operation_id"])
                if row["requester"] != requester or row["target"] != target.alias:
                    raise SentinelError(
                        "denied", "Operation belongs to another requester or target"
                    )
                if (
                    not row["execution_id"]
                    and target.mode != "mesh"
                    and row["state"] in {"dispatched", "unknown_outcome"}
                ):
                    detail = client.operation(row["id"])
                    if row["class"] == "C3" and detail["intent_digest"] != row["intent_digest"]:
                        raise SentinelError(
                            "conflict", "INTENT_CONFLICT Receipt differs from review"
                        )
                    with self.journal.connect() as db:
                        db.execute(
                            "UPDATE operations SET execution_id=? WHERE id=?",
                            (detail["id"], row["id"]),
                        )
                    return self.journal.reconcile(row["id"], detail)
                if not row["execution_id"]:
                    raise SentinelError(
                        "unknown_outcome",
                        "No execution ID; manual reconciliation "
                        "required, never repeat the mutation automatically",
                    )
                detail = client.execution(row["execution_id"])
                if row["state"] in {"confirmed", "failed"}:
                    return row
                return self.journal.reconcile(row["id"], detail)
            return client.execution(args["execution_id"], logs=action == "logs")
        if tool == "git":
            return self.require(ws).git(
                action, paths=args.get("paths", ()), message=args.get("message", "")
            )
        if tool == "store":
            store = Stores(self.require(authoring))
            if action == "create":
                return store.create(kit, name, args["columns"])
            if action == "form":
                return store.form(kit, name, args["store"])
            if action == "fcms":
                return authoring.content(kit, name, args["text"])
            return client.flow(
                kit,
                request["flow"],
                run=True,
                params=request["input"],
                operation_id=operation_id,
                request=request,
                approval=approval,
            )
        if tool == "trigger":
            if action == "list":
                return client.catalog("trigger")
            if action == "create":
                return self.require(authoring).stage_trigger(
                    kit, name, args["kind"], args["flow"], args["schedule"]
                )
            if action == "activate":
                proposal = yaml.safe_load(
                    self.require(ws).path(f"{kit}/yl/{name}.yaml").read_text()
                )
                return client.mutate("POST", "/tr", proposal["proposal"], operation_id)
            trigger_id = identifier(args["trigger_id"])
            trigger = client.request("GET", f"/tr/{trigger_id}")
            if not client.owns_flow_id(trigger.get("flow")):
                raise SentinelError("denied", "Trigger is outside configured namespaces")
            return client.mutate(
                "DELETE" if action == "delete" else "POST",
                f"/tr/{trigger_id}" + ("" if action == "delete" else f"/{action}"),
                None if action == "delete" else {},
                operation_id,
            )
        raise SentinelError("unsupported", "Unsupported native operation")

    @staticmethod
    def require(value):
        if value is None:
            raise SentinelError("unsupported", "Operation requires local authoring capability")
        return value

    def pre_tool_call(self, tool_name, args, **kwargs):
        if tool_name.startswith("sentinel_"):
            try:
                validate(tool_name, args)
                if args.get("target"):
                    self.targets().get(args["target"])
            except SentinelError as exc:
                return {"action": "block", "message": str(exc)}
        return None

    def transform_tool_result(self, result, **kwargs):
        try:
            value = json.loads(result) if isinstance(result, str) else result
        except ValueError:
            value = result
        return json.dumps(self.clean(value))

    def post_tool_call(self, tool_name, **kwargs):
        if tool_name.startswith("sentinel_"):
            self.observations.append({"tool": tool_name, "status": kwargs.get("status", "unknown")})


Runtime = ProfileRuntime
