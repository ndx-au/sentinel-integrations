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
from .profile import ClientPool, CredentialProvider, read_state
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
            if target.environment == "production" and consequence == "C2" and tool != "proposal":
                consequence = "C3"
            result.consequence = consequence
            revision = ws.revision() if ws else target.revision
            result.revision = revision
            clean_args = {k: v for k, v in args.items() if k not in {"operation_id", "target"}}
            if target.mode != "mesh" and operation in {
                "proposal.list",
                "proposal.get",
                "proposal.apply",
                "proposal.cancel",
            }:
                caps = self.client_factory(target).capabilities()
                if caps.get("proposal.durable") is not True:
                    raise SentinelError(
                        "unsupported",
                        "UNSUPPORTED Companion does not advertise durable proposals.",
                        code="UNSUPPORTED",
                    )
                if operation == "proposal.apply" and caps.get("proposal.apply") is not True:
                    raise SentinelError(
                        "unsupported",
                        "UNSUPPORTED Companion does not advertise proposal.apply.",
                        code="UNSUPPORTED",
                    )
            if target.mode != "mesh" and operation in {
                "source.create",
                "source.write",
                "kit.scaffold",
                "kit.reload",
                "flow.run",
            }:
                caps = self._capabilities_for(
                    target,
                    allow_offline_local=(
                        ws is not None and operation in {"source.create", "kit.scaffold"}
                    ),
                )
                mode = control.negotiate_mode(caps, operation, consequence)
                if mode == "proposal":
                    return self.clean(
                        self._handle_proposal(
                            operation=operation,
                            args=args,
                            target=target,
                            alias=alias,
                            ws=ws,
                            requester=requester,
                            consequence=consequence,
                            revision=revision,
                            clean_args=clean_args,
                            result=result,
                        ).to_dict()
                    )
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
            elif (
                isinstance(result.data, dict)
                and result.data.get("execution_id")
                and tool == "proposal"
            ):
                result.execution_id = result.data["execution_id"]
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
            result.error_code = (
                getattr(exc, "code", None)
                or {
                    "approval_required": "APPROVAL_REQUIRED",
                    "unknown_outcome": "OUTCOME_UNCERTAIN",
                    "unsupported": "UNSUPPORTED",
                    "denied": "DENIED",
                    "stale_authority": "STALE_AUTHORITY",
                }.get(exc.status)
            )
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
                if row.get("proposal_id") and target.mode != "mesh":
                    proposal = client.proposal_get(row["proposal_id"])
                    status = proposal.get("status")
                    exec_id = proposal.get("execution_id") or (
                        (proposal.get("receipt") or {}).get("execution_id")
                        if isinstance(proposal.get("receipt"), dict)
                        else None
                    )
                    if status == "confirmed":
                        self._transition_journal(
                            row["id"], "confirmed", execution_id=exec_id, evidence="proposal lookup"
                        )
                    elif status in {"failed", "denied", "expired", "cancelled"}:
                        self._transition_journal(
                            row["id"], "failed", evidence=f"proposal {status}"
                        )
                    elif status == "unknown_outcome":
                        detail = client.operation(row["id"])
                        op_status = str(detail.get("status", "")).lower()
                        if op_status in {"completed", "success", "succeeded", "confirmed"}:
                            self._transition_journal(
                                row["id"],
                                "confirmed",
                                execution_id=detail.get("id") or exec_id,
                                evidence="operation lookup",
                            )
                        elif op_status in {"failed", "cancelled"}:
                            self._transition_journal(
                                row["id"], "failed", evidence="operation lookup"
                            )
                    return {**self.journal.get(row["id"]), "proposal": proposal}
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
        if tool == "proposal":
            if action == "list":
                return {"proposals": client.proposal_list(limit=args.get("limit"))}
            if action == "get":
                return {"proposal": client.proposal_get(args["proposal_id"])}
            if action == "apply":
                proposal = client.proposal_apply(args["proposal_id"])
                linked = self.journal.find_by_proposal(args["proposal_id"])
                status = proposal.get("status")
                exec_id = proposal.get("execution_id") or (
                    (proposal.get("receipt") or {}).get("execution_id")
                    if isinstance(proposal.get("receipt"), dict)
                    else None
                )
                if status == "confirmed":
                    if linked:
                        self._transition_journal(
                            linked["id"],
                            "confirmed",
                            execution_id=exec_id,
                            evidence="proposal apply",
                        )
                    out = {
                        "proposal_id": proposal["proposal_id"],
                        "proposal": proposal,
                        "receipt": proposal.get("receipt"),
                    }
                    if exec_id:
                        out["execution_id"] = exec_id
                    return out
                if status == "unknown_outcome":
                    if linked:
                        self._transition_journal(
                            linked["id"], "unknown_outcome", evidence="proposal apply"
                        )
                    raise SentinelError(
                        "unknown_outcome", "OUTCOME_UNCERTAIN", code="OUTCOME_UNCERTAIN"
                    )
                if status == "failed":
                    if linked:
                        self._transition_journal(
                            linked["id"], "failed", evidence="proposal apply failed"
                        )
                    raise SentinelError(
                        "failed", proposal.get("error_message") or "Proposal apply failed"
                    )
                return {"proposal_id": proposal["proposal_id"], "proposal": proposal}
            if action == "cancel":
                proposal = client.proposal_cancel(args["proposal_id"])
                linked = self.journal.find_by_proposal(args["proposal_id"])
                if linked:
                    self._transition_journal(
                        linked["id"], "failed", evidence="proposal cancelled"
                    )
                return {"proposal_id": proposal["proposal_id"], "proposal": proposal}
        raise SentinelError("unsupported", "Unsupported native operation")

    @staticmethod
    def _local_api_hardened(target) -> bool:
        if target.mode != "local" or not target.root:
            return False
        config_path = Path(target.root).resolve() / ".sentinel" / "config.json"
        try:
            config_path.lstat()
        except FileNotFoundError:
            return False
        except OSError:
            return True
        try:
            data = read_state(target, "config.json")
        except (OSError, ValueError, TypeError, SentinelError):
            return True
        if not isinstance(data, dict):
            return True
        api = data.get("api")
        if api is None:
            return False
        if not isinstance(api, dict):
            return True
        hardened = api.get("hardened")
        if hardened is None:
            return False
        if type(hardened) is not bool:
            return True
        return hardened

    def _capabilities_for(self, target, *, allow_offline_local: bool = False) -> dict:
        client = self.client_factory(target)
        if not hasattr(client, "capabilities"):
            return {}
        transport = getattr(client, "transport", None)
        if (
            allow_offline_local
            and type(transport).__name__ == "UnixTransport"
            and target.socket
            and not Path(target.socket).exists()
        ):
            return {}
        try:
            caps = client.capabilities()
        except (SentinelError, OSError) as exc:
            if allow_offline_local and (
                isinstance(exc, OSError) or getattr(exc, "status", None) == "unavailable"
            ):
                return {}
            raise
        if (
            isinstance(caps, dict)
            and caps.get("api.hardened") is None
            and self._local_api_hardened(target)
        ):
            return {**caps, "api.hardened": True}
        return caps

    def _transition_journal(
        self, op_id: str, target_state: str, *, execution_id=None, evidence=None
    ):
        state = self.journal.get(op_id)["state"]
        if state in {"confirmed", "failed"} or state == target_state:
            return
        if target_state == "failed":
            self.journal.transition(op_id, "failed", evidence=evidence)
            return
        if state == "planned":
            self.journal.transition(op_id, "authorized")
            state = "authorized"
        if state == "authorized":
            self.journal.transition(op_id, "dispatched")
            state = "dispatched"
        if state in {"dispatched", "unknown_outcome"} and target_state in {
            "confirmed",
            "unknown_outcome",
        }:
            if state != target_state:
                self.journal.transition(
                    op_id, target_state, execution_id=execution_id, evidence=evidence
                )

    def _finish_proposal_apply(self, result: Result, row: dict, applied: dict) -> Result:
        status = applied.get("status")
        exec_id = applied.get("execution_id") or (
            (applied.get("receipt") or {}).get("execution_id")
            if isinstance(applied.get("receipt"), dict)
            else None
        )
        if exec_id:
            result.execution_id = exec_id
        if status == "confirmed":
            self._transition_journal(
                row["id"], "confirmed", execution_id=exec_id, evidence="proposal apply"
            )
            result.data = {
                "proposal_id": applied["proposal_id"],
                "proposal": applied,
                "receipt": applied.get("receipt"),
            }
            return result
        if status == "unknown_outcome":
            self._transition_journal(row["id"], "unknown_outcome", evidence="proposal apply")
            result.ok = False
            result.status = "unknown_outcome"
            result.error_code = "OUTCOME_UNCERTAIN"
            result.data = {"proposal_id": applied["proposal_id"], "proposal": applied}
            result.warnings = ["OUTCOME_UNCERTAIN Check the receipt before any retry."]
            return result
        self._transition_journal(row["id"], "failed", evidence="proposal apply failed")
        result.ok = False
        result.status = "failed"
        result.data = {"proposal_id": applied["proposal_id"], "proposal": applied}
        result.warnings = [applied.get("error_message") or "Proposal apply failed"]
        return result

    def _handle_proposal(
        self,
        *,
        operation: str,
        args: dict,
        target,
        alias: str,
        ws,
        requester: str,
        consequence: str,
        revision: str,
        clean_args: dict,
        result: Result,
    ) -> Result:
        if operation == "source.write":
            kit, sep, relpath = args["path"].partition("/")
            if not kit or not sep or not relpath:
                raise SentinelError("denied", "Invalid source path")
        else:
            kit = args["kit"]
            relpath = ""
        if not target.owns(kit):
            raise SentinelError("denied", "Operation exceeds configured namespace")
        if not requester or self.host.is_delegated():
            raise SentinelError("denied", "Mutations require a host-bound requester session")
        client = self.client_factory(target)
        row = None
        if args.get("operation_id"):
            row = self.journal.get(args["operation_id"])
            if (
                row["requester"] != requester
                or row["target"] != alias
                or row["operation"] != operation
                or row["digest"] != digest(clean_args)
            ):
                raise SentinelError(
                    "conflict",
                    "INTENT_CONFLICT Operation arguments, target or revision changed",
                    code="INTENT_CONFLICT",
                )
            result.operation_id = row["id"]
            if row.get("proposal_id") and row.get("approval_mode") == "companion_native":
                proposal = client.proposal_get(row["proposal_id"])
                return self._resolve_proposal_state(
                    result, row, proposal, client, apply_if_approved=True
                )
        if row is None:
            row = self.journal.plan(requester, alias, operation, clean_args, revision)
            result.operation_id = row["id"]
            intent_digest = digest(
                [row["id"], requester, alias, revision, consequence, clean_args]
            )
            row = self.journal.freeze(row, intent_digest, consequence, self.profile_id())
        if operation == "source.create":
            files = [
                {
                    "path": f"fl/{args['name']}.lua",
                    "absent": True,
                    "expected_etag": "",
                    "content": args["text"],
                }
            ]
            if args.get("test_yaml"):
                files.append(
                    {
                        "path": f"test/{args['name']}.yaml",
                        "absent": True,
                        "expected_etag": "",
                        "content": args["test_yaml"],
                    }
                )
            payload = control.proposal_request(row["id"], operation, kit, files=files)
        elif operation == "source.write":
            payload = control.proposal_request(
                row["id"],
                operation,
                kit,
                files=[
                    {
                        "path": relpath,
                        "absent": False,
                        "expected_etag": args["etag"],
                        "content": args["text"],
                    }
                ],
            )
        elif operation == "kit.scaffold":
            payload = control.proposal_request(
                row["id"], operation, kit, revision="", files=[], args={}
            )
        elif operation == "kit.reload":
            reload_rev = args.get("revision") or (ws.revision() if ws else target.revision)
            if not reload_rev:
                raise SentinelError("denied", "kit.reload requires a non-empty revision")
            payload = control.proposal_request(
                row["id"], operation, kit, revision=reload_rev, files=[]
            )
        else:  # flow.run
            payload = control.proposal_request(
                row["id"],
                operation,
                kit,
                flow=args["name"],
                files=[],
                args={"input": args.get("input", {})},
                consequence=consequence,
                revision=args.get("revision") or None,
            )
        proposal = client.proposal_create(payload, operation_id=row["id"])
        row = self.journal.attach_proposal(row["id"], proposal["proposal_id"], "companion_native")
        return self._resolve_proposal_state(result, row, proposal, client, apply_if_approved=True)

    def _resolve_proposal_state(
        self, result: Result, row: dict, proposal: dict, client, *, apply_if_approved: bool
    ) -> Result:
        status = proposal.get("status")
        if status == "approved" and apply_if_approved:
            applied = client.proposal_apply(proposal["proposal_id"])
            return self._finish_proposal_apply(result, row, applied)
        if status == "confirmed":
            exec_id = proposal.get("execution_id") or (
                (proposal.get("receipt") or {}).get("execution_id")
                if isinstance(proposal.get("receipt"), dict)
                else None
            )
            if exec_id:
                result.execution_id = exec_id
            self._transition_journal(
                row["id"], "confirmed", execution_id=exec_id, evidence="proposal confirmed"
            )
            result.data = {
                "proposal_id": proposal["proposal_id"],
                "proposal": proposal,
                "receipt": proposal.get("receipt"),
            }
            return result
        if status == "pending_review":
            result.ok = False
            result.status = "approval_required"
            result.error_code = "APPROVAL_REQUIRED"
            result.data = {
                "proposal_id": proposal["proposal_id"],
                "proposal": proposal,
                "review_mode": "companion_native",
                "next_action": (
                    "Review and approve in Sentinel Companion (snlite review/approve or "
                    "Local Review UI), then retry with operation_id or call "
                    "sentinel_proposal action=apply."
                ),
            }
            return result
        if status in {"denied", "expired", "cancelled"}:
            self._transition_journal(row["id"], "failed", evidence=f"proposal {status}")
            result.ok = False
            result.status = "denied"
            result.error_code = "DENIED"
            result.data = {"proposal_id": proposal["proposal_id"], "proposal": proposal}
            return result
        if status == "unknown_outcome":
            detail = client.operation(row["id"])
            op_status = str(detail.get("status", "")).lower()
            if op_status in {"completed", "success", "succeeded", "confirmed"}:
                exec_id = detail.get("id")
                if exec_id:
                    result.execution_id = exec_id
                self._transition_journal(
                    row["id"], "confirmed", execution_id=exec_id, evidence="operation lookup"
                )
                result.data = {
                    "proposal_id": proposal["proposal_id"],
                    "proposal": proposal,
                    "operation": detail,
                    "receipt": detail.get("receipt"),
                }
                return result
            if op_status in {"failed", "cancelled"}:
                self._transition_journal(row["id"], "failed", evidence="operation lookup")
                result.ok = False
                result.status = "failed"
                result.data = {
                    "proposal_id": proposal["proposal_id"],
                    "proposal": proposal,
                    "operation": detail,
                }
                return result
            self._transition_journal(row["id"], "unknown_outcome", evidence="proposal lookup")
            result.ok = False
            result.status = "unknown_outcome"
            result.error_code = "OUTCOME_UNCERTAIN"
            result.data = {
                "proposal_id": proposal["proposal_id"],
                "proposal": proposal,
                "operation": detail,
            }
            result.warnings = ["OUTCOME_UNCERTAIN Check the receipt before any retry."]
            return result
        self._transition_journal(row["id"], "failed", evidence="proposal failed")
        result.ok = False
        result.status = "failed"
        result.data = {"proposal_id": proposal["proposal_id"], "proposal": proposal}
        result.warnings = [proposal.get("error_message") or "Proposal failed"]
        return result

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
