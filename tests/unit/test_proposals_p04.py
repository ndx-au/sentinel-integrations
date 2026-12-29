"""Unit tests for P04 Companion-native durable proposal workflow."""

from __future__ import annotations

import base64
import json
import os
import secrets
import sqlite3

import pytest

from ndx_sentinel import control
from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.client import Client
from ndx_sentinel.commands import command
from ndx_sentinel.journal import Journal
from ndx_sentinel.models import SentinelError
from ndx_sentinel.runtime import ProfileRuntime
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.transport import Response

# ---------------------------------------------------------------------------
# 1. control.negotiate_mode() matrix
# ---------------------------------------------------------------------------


def test_negotiate_mode_proposal_for_authoring_source_create():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.source.create": True,
    }
    assert control.negotiate_mode(caps, "source.create", "C3") == "proposal"


def test_negotiate_mode_durable_without_apply_fails_closed():
    caps = {
        "proposal.durable": True,
        "proposal.apply": False,
        "authoring.source.create": True,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "source.create", "C3")
    assert exc.value.status == "unsupported"


def test_negotiate_mode_missing_authoring_capability_never_downgrades():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.source.write": False,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "source.write", "C3")
    assert exc.value.status == "unsupported"


def test_negotiate_mode_flow_run_c3_native_review():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "approval.native_review": True,
    }
    assert control.negotiate_mode(caps, "flow.run", "C3") == "proposal"


def test_negotiate_mode_flow_run_c3_legacy_hmac_fallback():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    assert control.negotiate_mode(caps, "flow.run", "C3") == "legacy_hmac"


def test_negotiate_mode_flow_run_c3_hardened_fail_closed():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "approval.native_review": False,
        "approval.legacy_evidence": False,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "flow.run", "C3")
    assert exc.value.status == "unsupported"


def test_negotiate_mode_legacy_when_durable_false_and_legacy_enabled():
    caps = {
        "proposal.durable": False,
        "approval.legacy_evidence": True,
    }
    assert control.negotiate_mode(caps, "source.create", "C3") == "legacy"
    assert control.negotiate_mode(caps, "flow.run", "C3") == "legacy"


def test_negotiate_mode_legacy_disabled_on_c3_fails_closed():
    caps = {
        "proposal.durable": False,
        "approval.legacy_evidence": False,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "flow.run", "C3")
    assert exc.value.status == "unsupported"


@pytest.mark.parametrize(
    "operation,cap_key,consequence",
    [
        ("source.create", "authoring.source.create", "C3"),
        ("source.write", "authoring.source.write", "C3"),
        ("kit.scaffold", "authoring.kit.scaffold", "C2"),
        ("kit.reload", "authoring.kit.reload", "C2"),
    ],
)
def test_negotiate_mode_authoring_unhardened_without_native_review_uses_legacy(
    operation, cap_key, consequence
):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        cap_key: True,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    assert control.negotiate_mode(caps, operation, consequence) == "legacy"
    assert control.negotiate_mode({**caps, "api.hardened": False}, operation, consequence) == (
        "legacy"
    )
    assert control.negotiate_mode({**caps, "api.hardened": None}, operation, consequence) == (
        "legacy"
    )


@pytest.mark.parametrize("bad_hardened", ["true", "false", 1, 0, "", [], {}])
def test_negotiate_mode_non_bool_api_hardened_fails_closed(bad_hardened):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": True,
        "api.hardened": bad_hardened,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    assert control.negotiate_mode(caps, "kit.reload", "C2") == "proposal"
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "flow.run", "C3")
    assert exc.value.status == "unsupported"


@pytest.mark.parametrize(
    "operation,cap_key,consequence",
    [
        ("source.create", "authoring.source.create", "C3"),
        ("source.write", "authoring.source.write", "C3"),
        ("kit.scaffold", "authoring.kit.scaffold", "C2"),
        ("kit.reload", "authoring.kit.reload", "C2"),
    ],
)
def test_negotiate_mode_authoring_hardened_or_native_review_never_downgrades(
    operation, cap_key, consequence
):
    base = {
        "proposal.durable": True,
        "proposal.apply": True,
        cap_key: True,
        "approval.legacy_evidence": True,
    }
    assert (
        control.negotiate_mode({**base, "approval.native_review": True}, operation, consequence)
        == "proposal"
    )
    assert (
        control.negotiate_mode(
            {**base, "api.hardened": True, "approval.native_review": False},
            operation,
            consequence,
        )
        == "proposal"
    )
    assert (
        control.negotiate_mode(
            {**base, "approval.native_review": False, "approval.legacy_evidence": False},
            operation,
            consequence,
        )
        == "proposal"
    )


def test_negotiate_mode_flow_run_c3_hardened_without_native_review_fails_closed():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "api.hardened": True,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "flow.run", "C3")
    assert exc.value.status == "unsupported"


def test_negotiate_mode_missing_authoring_capability_fails_closed_even_without_native_review():
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": False,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    with pytest.raises(SentinelError) as exc:
        control.negotiate_mode(caps, "kit.reload", "C2")
    assert exc.value.status == "unsupported"


# ---------------------------------------------------------------------------
# 2. control.proposal_request() strict schema & reserved args
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_key",
    [
        "operator",
        "OPERATOR",
        "approval",
        "Approval",
        "approved",
        "APPROVED",
        "approval_id",
        "Approval_Id",
        "principal",
        "principal_id",
        "approver",
        "approval_channel",
    ],
)
def test_proposal_request_rejects_reserved_args_recursively(bad_key):
    with pytest.raises(SentinelError) as exc:
        control.proposal_request("op_1", "source.create", "agent.crm", args={bad_key: "x"})
    assert exc.value.status == "denied"

    with pytest.raises(SentinelError) as exc_nested:
        control.proposal_request(
            "op_2",
            "flow.run",
            "agent.crm",
            args={"nested": [{"inner": {bad_key: True}}]},
        )
    assert exc_nested.value.status == "denied"


def test_proposal_request_emits_exact_allowed_keys_only():
    minimal = control.proposal_request("op_min", "kit.reload", "agent.crm")
    assert set(minimal.keys()) == {"operation_id", "operation", "kit"}
    assert minimal == {
        "operation_id": "op_min",
        "operation": "kit.reload",
        "kit": "agent.crm",
    }

    full = control.proposal_request(
        "op_full",
        "flow.run",
        "agent.crm",
        revision="rev-1",
        files=[{"path": "flows/a.lua", "content": "return {}"}],
        args={"name": "lookup"},
        flow="lookup",
        consequence="C3",
    )
    assert set(full.keys()) == {
        "operation_id",
        "operation",
        "kit",
        "revision",
        "files",
        "args",
        "flow",
        "class",
    }
    assert full["class"] == "C3"


def test_proposal_request_requires_operation_id():
    with pytest.raises(SentinelError) as exc:
        control.proposal_request("", "kit.reload", "agent.crm")
    assert exc.value.status == "denied"


# ---------------------------------------------------------------------------
# 3. Client proposal methods & error mapping
# ---------------------------------------------------------------------------


class _StaticTransport:
    def __init__(self, handler):
        self._handler = handler
        self.calls: list[tuple[str, str, dict | None, str | None]] = []

    def request(self, method: str, path: str, payload=None, *, operation_id=None):
        self.calls.append((method, path, payload, operation_id))
        return self._handler(method, path, payload, operation_id)


def _client_with(handler, *, namespaces=("agent",)):
    target = Target(
        "companion",
        mode="direct",
        origin="https://companion.example.test",
        namespaces=list(namespaces),
    )
    return Client(target, transport=_StaticTransport(handler))


@pytest.mark.parametrize(
    "terminal_status",
    ["denied", "expired", "cancelled", "failed", "unknown_outcome"],
)
def test_client_proposal_get_and_list_do_not_raise_on_terminal_statuses(terminal_status):
    proposal = {"proposal_id": "prop_1", "status": terminal_status}

    def handler(method, path, _payload, _op_id):
        if method == "GET" and path == "/v2/proposals/prop_1":
            return Response(200, {"ok": True, "proposal": proposal})
        if method == "GET" and path.startswith("/v2/proposals"):
            return Response(200, {"ok": True, "proposals": [proposal]})
        raise AssertionError(f"Unexpected call {method} {path}")

    client = _client_with(handler)
    assert client.proposal_get("prop_1")["status"] == terminal_status
    listed = client.proposal_list(limit=10)
    assert len(listed) == 1 and listed[0]["status"] == terminal_status


@pytest.mark.parametrize(
    "http_status,body,mutating,expected_status",
    [
        (409, {"ok": False, "code": "INTENT_CONFLICT"}, True, "conflict"),
        (409, {"ok": False, "code": "SOURCE.CONFLICT"}, True, "conflict"),
        (429, {"ok": False, "code": "RATE_LIMITED"}, False, "unavailable"),
        (503, {"ok": False, "code": "RESOURCE_BUSY"}, True, "unavailable"),
        (504, {"ok": False, "code": "DEADLINE_EXCEEDED"}, True, "unknown_outcome"),
        (504, {"ok": False, "code": "DEADLINE_EXCEEDED"}, False, "unavailable"),
        (413, {"ok": False, "code": "PAYLOAD_TOO_LARGE"}, True, "failed"),
        (200, {"ok": False, "err": "APPROVAL_REQUIRED"}, True, "approval_required"),
        (200, {"ok": False, "err": "STALE_AUTHORITY"}, True, "stale_authority"),
        (200, {"ok": False, "err": "OUTCOME_UNCERTAIN"}, True, "unknown_outcome"),
        (200, {"ok": False, "err": "UNSUPPORTED"}, False, "unsupported"),
        (200, {"ok": False, "err": "DENIED"}, False, "denied"),
    ],
)
def test_client_proposal_error_mapping(http_status, body, mutating, expected_status):
    client = _client_with(lambda *_a: Response(http_status, body))
    with pytest.raises(SentinelError) as exc:
        if mutating:
            client.proposal_apply("prop_err")
        else:
            client.proposal_get("prop_err")
    assert exc.value.status == expected_status


def test_client_operation_handles_authoring_receipt_without_execution_and_enforces_ownership():
    def handler(_method, path, _payload, _op_id):
        if path == "/v2/operations/op_owned":
            return Response(
                200,
                {
                    "ok": True,
                    "execution": None,
                    "operation": {"operation_id": "op_owned", "kit": "agent.crm"},
                    "receipt": {"operation_id": "op_owned", "kit": "agent.crm", "etag": "e1"},
                },
            )
        if path == "/v2/operations/op_foreign":
            return Response(
                200,
                {
                    "ok": True,
                    "execution": None,
                    "operation": {"operation_id": "op_foreign", "kit": "other.kit"},
                    "receipt": {"operation_id": "op_foreign", "kit": "other.kit"},
                },
            )
        raise AssertionError(path)

    client = _client_with(handler, namespaces=("agent",))
    detail = client.operation("op_owned")
    assert detail["operation_id"] == "op_owned"
    assert detail["receipt"]["etag"] == "e1"

    with pytest.raises(SentinelError) as exc:
        client.operation("op_foreign")
    assert exc.value.status == "denied"


# ---------------------------------------------------------------------------
# 4. Journal additive migration
# ---------------------------------------------------------------------------


def test_journal_additive_migration_preserves_rows_and_supports_proposals(tmp_path):
    state_dir = tmp_path / "state"
    state_dir.mkdir(mode=0o700)
    db_path = state_dir / "operations.sqlite3"

    # Create a pre-P04 schema without proposal_id or approval_mode.
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE operations (
            id TEXT PRIMARY KEY, requester TEXT NOT NULL, target TEXT NOT NULL,
            operation TEXT NOT NULL, args TEXT NOT NULL, digest TEXT NOT NULL,
            revision TEXT NOT NULL, state TEXT NOT NULL, execution_id TEXT,
            evidence TEXT, created REAL NOT NULL)"""
    )
    conn.execute(
        """INSERT INTO operations VALUES (
            'op_legacy', 'session-a', 'personal', 'source.create', '{}',
            'abc', 'rev-0', 'planned', NULL, NULL, 1000.0)"""
    )
    conn.commit()
    conn.close()
    os.chmod(db_path, 0o600)

    journal = Journal(db_path)
    legacy = journal.get("op_legacy")
    assert legacy["id"] == "op_legacy"
    assert legacy["proposal_id"] is None
    assert legacy["approval_mode"] is None

    updated = journal.attach_proposal("op_legacy", "prop_99", approval_mode="companion_native")
    assert updated["proposal_id"] == "prop_99"
    assert updated["approval_mode"] == "companion_native"

    found = journal.find_by_proposal("prop_99")
    assert found is not None and found["id"] == "op_legacy"
    assert journal.find_by_proposal("prop_missing") is None


# ---------------------------------------------------------------------------
# 5. ProfileRuntime + Commands Companion-native flow & no-silent-downgrade
# ---------------------------------------------------------------------------


class FakeCompanionTransport:
    """In-memory fake Control v2 Companion transport for P04 runtime tests."""

    def __init__(self, capabilities: dict, *, auto_approve_c2: bool = True):
        self.capabilities = {"api_version": "2", **capabilities}
        self.auto_approve_c2 = auto_approve_c2
        self.proposals: dict[str, dict] = {}
        self.calls: list[tuple[str, str, dict | None, str | None]] = []
        self._seq = 0

    def request(self, method: str, path: str, payload=None, *, operation_id=None):
        self.calls.append((method, path, payload, operation_id))
        if method == "GET" and path == "/v2/capabilities":
            return Response(200, dict(self.capabilities))
        if method == "GET" and path == "/v2/identity":
            return Response(200, {"principal": "companion-test", "edition": "companion"})
        if method == "POST" and path == "/v2/proposals":
            self._seq += 1
            pid = f"prop_{self._seq}"
            op = (payload or {}).get("operation")
            consequence = "C2" if op == "kit.scaffold" else (payload or {}).get("class", "C3")
            status = (
                "approved"
                if (self.auto_approve_c2 and consequence == "C2")
                else "pending_review"
            )
            prop = {
                "proposal_id": pid,
                "operation_id": (payload or {}).get("operation_id") or operation_id,
                "operation": (payload or {}).get("operation"),
                "kit": (payload or {}).get("kit"),
                "status": status,
                "class": consequence,
            }
            self.proposals[pid] = prop
            return Response(200, {"ok": True, "proposal": dict(prop)})
        if method == "GET" and path.startswith("/v2/proposals/"):
            pid = path.removeprefix("/v2/proposals/")
            prop = self.proposals.get(pid)
            if not prop:
                return Response(404, {"ok": False, "code": "NOT_FOUND"})
            return Response(200, {"ok": True, "proposal": dict(prop)})
        if method == "GET" and path.startswith("/v2/proposals"):
            return Response(
                200,
                {"ok": True, "proposals": [dict(p) for p in self.proposals.values()]},
            )
        if method == "POST" and path.endswith("/apply"):
            pid = path.removeprefix("/v2/proposals/").removesuffix("/apply")
            prop = self.proposals.get(pid)
            if not prop:
                return Response(404, {"ok": False, "code": "NOT_FOUND"})
            if prop["status"] != "approved":
                return Response(200, {"ok": False, "code": "APPROVAL_REQUIRED"})
            prop["status"] = "confirmed"
            prop["receipt"] = {
                "operation_id": prop["operation_id"],
                "proposal_id": pid,
                "kit": prop["kit"],
                "status": "completed",
            }
            return Response(200, {"ok": True, "proposal": dict(prop)})
        if method == "POST" and path.endswith("/cancel"):
            pid = path.removeprefix("/v2/proposals/").removesuffix("/cancel")
            prop = self.proposals.get(pid)
            if not prop:
                return Response(404, {"ok": False, "code": "NOT_FOUND"})
            prop["status"] = "cancelled"
            return Response(200, {"ok": True, "proposal": dict(prop)})
        if method == "POST" and path == "/v2/operations":
            return Response(
                200,
                {
                    "ok": True,
                    "execution": {
                        "execution_id": "ex_legacy_1",
                        "operation_id": payload["operation_id"],
                        "kit": payload["kit"],
                        "flow": payload["flow"],
                        "status": "completed",
                    },
                    "receipt": {"operation_id": payload["operation_id"], "status": "completed"},
                },
            )
        if method == "POST" and path.startswith("/hl/kt/") and path.endswith("/rl"):
            return Response(200, {"ok": True})
        raise AssertionError(f"Unhandled fake transport request: {method} {path}")


def _companion_runtime(tmp_path, capabilities: dict, *, with_root: bool = False):
    transport = FakeCompanionTransport(capabilities)
    root_path = None
    if with_root:
        root_path = tmp_path / "workspace"
        root_path.mkdir(parents=True)
        (root_path / ".sentinel").mkdir(mode=0o700)
        (root_path / ".sentinel/personal.json").write_text(
            json.dumps({"profile": "personal-v2", "target": "personal", "root": str(root_path)})
        )
    target = Target(
        "personal",
        mode="direct" if not with_root else "local",
        origin="https://companion.example.test" if not with_root else "http://127.0.0.1:8080",
        root=str(root_path) if root_path else "",
        personal=with_root,
        isolation_verified=True,
        namespaces=("agent",),
    )
    client = Client(target, transport=transport)
    rt = ProfileRuntime(
        TargetRegistry({"personal": target}),
        state_dir=tmp_path / "state",
        requester=lambda: "session-a",
        client_factory=lambda _t: client,
    )
    return rt, transport, root_path


_FULL_PROPOSAL_CAPS = {
    "proposal.durable": True,
    "proposal.apply": True,
    "authoring.source.create": True,
    "authoring.source.write": True,
    "authoring.kit.scaffold": True,
    "authoring.kit.reload": True,
    "approval.native_review": True,
}


def test_source_create_companion_native_proposal_approve_refused_deny_cancels_and_apply(tmp_path):
    rt, transport, root_path = _companion_runtime(tmp_path, _FULL_PROPOSAL_CAPS, with_root=True)

    # 1. source.create creates a proposal via POST /v2/proposals, does not touch local disk
    res = rt.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.crm",
            "name": "lookup",
            "text": "return function(ctx) return {} end",
        },
    )
    assert res["status"] == "approval_required"
    proposal_id = res["data"]["proposal_id"]
    op_id = res["operation_id"]
    assert proposal_id in transport.proposals
    assert not (root_path / "kits" / "agent.crm").exists()

    # 2. /sentinel-approve refuses cleanly for companion_native operations
    rt.human_verifier = lambda **kw: HumanPrincipal(kw["requester"], "human")
    approve_res = json.loads(
        command(rt, "sentinel-approve")(op_id, session_key="session-a", platform="cli")
    )
    assert approve_res["ok"] is False
    assert approve_res["status"] == "denied"

    # 3. After Companion transitions proposal to approved, retrying source.create with same
    #    operation_id calls POST /v2/proposals/{id}/apply and returns ok=True with receipt
    transport.proposals[proposal_id]["status"] = "approved"
    applied = rt.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.crm",
            "name": "lookup",
            "text": "return function(ctx) return {} end",
            "operation_id": op_id,
        },
    )
    assert applied["ok"] is True
    assert any(
        m == "POST" and p == f"/v2/proposals/{proposal_id}/apply"
        for m, p, _pl, _oid in transport.calls
    )
    assert applied["data"].get("receipt") or applied["data"].get("proposal", {}).get("receipt")

    # 4. /sentinel-deny cancels a pending proposal remotely
    res2 = rt.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.crm",
            "name": "other",
            "text": "return function(ctx) return {} end",
        },
    )
    op_id_2 = res2["operation_id"]
    pid_2 = res2["data"]["proposal_id"]
    deny_res = json.loads(
        command(rt, "sentinel-deny")(op_id_2, session_key="session-a", platform="cli")
    )
    assert deny_res["ok"] is True
    assert transport.proposals[pid_2]["status"] == "cancelled"
    assert any(
        m == "POST" and p == f"/v2/proposals/{pid_2}/cancel"
        for m, p, _pl, _oid in transport.calls
    )


def test_sentinel_proposal_apply_action_returns_receipt(tmp_path):
    rt, transport, _ = _companion_runtime(tmp_path, _FULL_PROPOSAL_CAPS, with_root=False)
    res = rt.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.crm",
            "name": "alpha",
            "text": "return function(ctx) return {} end",
        },
    )
    assert res["status"] == "approval_required"
    pid = res["data"]["proposal_id"]
    transport.proposals[pid]["status"] = "approved"

    applied = rt.handle("sentinel_proposal", {"action": "apply", "proposal_id": pid})
    assert applied["ok"] is True
    assert transport.proposals[pid]["status"] == "confirmed"


def test_authoring_and_c3_flow_run_work_without_local_workspace_root(tmp_path):
    rt, transport, _ = _companion_runtime(tmp_path, _FULL_PROPOSAL_CAPS, with_root=False)

    # kit.scaffold is C2 -> auto-approved and immediately applied
    scaffold = rt.handle("sentinel_kit", {"action": "scaffold", "kit": "agent.crm"})
    assert scaffold["ok"] is True
    assert any(m == "POST" and p.endswith("/apply") for m, p, _pl, _oid in transport.calls)

    # source.write without local root
    write_res = rt.handle(
        "sentinel_source",
        {
            "action": "write",
            "path": "agent.crm/fl/alpha.lua",
            "etag": "etag-1",
            "text": "return function(ctx) return {ok=true} end",
        },
    )
    assert write_res["status"] == "approval_required"
    assert write_res["data"]["proposal_id"] in transport.proposals

    # kit.reload without local root
    reload_res = rt.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})
    assert reload_res["status"] == "approval_required"
    assert reload_res["data"]["proposal_id"] in transport.proposals

    # C3 flow.run without local root
    flow_res = rt.handle(
        "sentinel_flow",
        {"action": "run", "kit": "agent.crm", "name": "quotes_drop"},
    )
    assert flow_res["status"] == "approval_required"
    assert flow_res["data"]["proposal_id"] in transport.proposals


def test_legacy_companion_preserves_hmac_flow_and_proposal_tool_unsupported(tmp_path):
    legacy_caps = {
        "proposal.durable": False,
        "approval.legacy_evidence": True,
    }
    rt, transport, root_path = _companion_runtime(tmp_path, legacy_caps, with_root=True)

    # Configure local HMAC approval key for legacy C3 flow.run
    control_json = root_path / ".sentinel/control.json"
    control_json.write_text(json.dumps({"key": base64.b64encode(secrets.token_bytes(32)).decode()}))
    control_json.chmod(0o600)

    # sentinel_proposal must return unsupported on legacy Companion
    prop_res = rt.handle("sentinel_proposal", {"action": "list"})
    assert prop_res["ok"] is False
    assert prop_res["status"] == "unsupported"

    # Legacy C3 flow.run still uses local Approvals + HMAC ApprovalEvidence via /v2/operations
    planned = rt.handle(
        "sentinel_flow",
        {"action": "run", "kit": "agent.crm", "name": "quotes_drop"},
    )
    assert planned["status"] == "approval_required"
    op_id = planned["operation_id"]
    Approvals(rt.journal).approve(op_id, HumanPrincipal("session-a", "verified-human"))

    executed = rt.handle(
        "sentinel_flow",
        {"action": "run", "kit": "agent.crm", "name": "quotes_drop", "operation_id": op_id},
    )
    assert executed["ok"] is True
    ops_calls = [pl for m, p, pl, _oid in transport.calls if m == "POST" and p == "/v2/operations"]
    assert len(ops_calls) == 1
    assert "approval" in ops_calls[0] and "signature" in ops_calls[0]["approval"]


def test_local_hardened_config_blocks_unhardened_legacy_fallback(tmp_path):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.source.create": True,
        "authoring.kit.reload": True,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    rt, transport, root_path = _companion_runtime(tmp_path, caps, with_root=True)
    cfg = root_path / ".sentinel/config.json"
    cfg.write_text(json.dumps({"api": {"hardened": True}}))
    cfg.chmod(0o600)

    reload_res = rt.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})
    assert reload_res["status"] == "approval_required"
    assert any(m == "POST" and p == "/v2/proposals" for m, p, _pl, _oid in transport.calls)
    assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in transport.calls)

    create_res = rt.handle(
        "sentinel_source",
        {
            "action": "create",
            "kit": "agent.crm",
            "name": "blocked",
            "text": "return function(ctx) return {} end",
        },
    )
    assert create_res["status"] == "approval_required"
    assert not (root_path / "agent.crm" / "fl" / "blocked.lua").exists()


def test_local_unhardened_config_allows_legacy_kit_reload_without_native_review(tmp_path):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": True,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    rt, transport, root_path = _companion_runtime(tmp_path, caps, with_root=True)
    cfg = root_path / ".sentinel/config.json"
    cfg.write_text(json.dumps({"api": {"hardened": False}}))
    cfg.chmod(0o600)

    reload_res = rt.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})
    assert reload_res["ok"] is True, reload_res
    assert any(m == "POST" and p == "/hl/kt/agent/crm/rl" for m, p, _pl, _oid in transport.calls)
    assert not any(m == "POST" and p == "/v2/proposals" for m, p, _pl, _oid in transport.calls)


@pytest.mark.parametrize(
    "raw_payload",
    [
        "{not valid json",
        json.dumps([]),
        json.dumps("string-root"),
        json.dumps({"api": []}),
        json.dumps({"api": True}),
        json.dumps({"api": {"hardened": "true"}}),
        json.dumps({"api": {"hardened": 1}}),
        json.dumps({"api": {"hardened": 0}}),
    ],
)
def test_local_config_malformed_or_non_bool_hardened_fails_closed(tmp_path, raw_payload):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": True,
        "api.hardened": None,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    rt, transport, root_path = _companion_runtime(tmp_path, caps, with_root=True)
    cfg = root_path / ".sentinel/config.json"
    cfg.write_text(raw_payload)
    cfg.chmod(0o600)

    reload_res = rt.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})
    assert reload_res["status"] == "approval_required"
    assert any(m == "POST" and p == "/v2/proposals" for m, p, _pl, _oid in transport.calls)
    assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in transport.calls)

    flow_res = rt.handle(
        "sentinel_flow",
        {"action": "run", "kit": "agent.crm", "name": "quotes_drop"},
    )
    assert flow_res["status"] == "unsupported"


def test_local_config_unsafe_permissions_unreadable_and_symlink_fail_closed(tmp_path):
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": True,
        "api.hardened": None,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }

    # 1. Non-0600 permissions fail closed
    rt1, tr1, root1 = _companion_runtime(tmp_path / "perm", caps, with_root=True)
    cfg1 = root1 / ".sentinel/config.json"
    cfg1.write_text(json.dumps({"api": {"hardened": False}}))
    cfg1.chmod(0o644)
    assert rt1.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})["status"] == (
        "approval_required"
    )
    assert rt1.handle("sentinel_flow", {"action": "run", "kit": "agent.crm", "name": "drop"})[
        "status"
    ] == "unsupported"
    assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in tr1.calls)

    # 2. Unreadable (0000) config fails closed
    rt2, tr2, root2 = _companion_runtime(tmp_path / "unreadable", caps, with_root=True)
    cfg2 = root2 / ".sentinel/config.json"
    cfg2.write_text(json.dumps({"api": {"hardened": False}}))
    cfg2.chmod(0o000)
    try:
        assert rt2.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})["status"] == (
            "approval_required"
        )
        assert rt2.handle("sentinel_flow", {"action": "run", "kit": "agent.crm", "name": "drop"})[
            "status"
        ] == "unsupported"
        assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in tr2.calls)
    finally:
        cfg2.chmod(0o600)

    # 3. Symlinked config (both target-present and dangling) fails closed
    for label, create_target in (("symlink_live", True), ("symlink_dangling", False)):
        sub = tmp_path / label
        rt_s, tr_s, root_s = _companion_runtime(sub, caps, with_root=True)
        outside = sub / "outside.json"
        if create_target:
            outside.write_text(json.dumps({"api": {"hardened": False}}))
            outside.chmod(0o600)
        (root_s / ".sentinel/config.json").symlink_to(outside)
        assert rt_s.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})["status"] == (
            "approval_required"
        )
        assert rt_s.handle(
            "sentinel_flow", {"action": "run", "kit": "agent.crm", "name": "drop"}
        )["status"] == "unsupported"
        assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in tr_s.calls)

    # 4. Non-directory .sentinel path causes lstat OSError (NotADirectoryError) -> fails closed
    sub_nd = tmp_path / "not_a_dir"
    rt_nd, tr_nd, root_nd = _companion_runtime(sub_nd, caps, with_root=True)
    (root_nd / ".sentinel/personal.json").unlink()
    (root_nd / ".sentinel").rmdir()
    (root_nd / ".sentinel").write_text("not-a-directory")
    assert rt_nd.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})["status"] == (
        "approval_required"
    )
    assert rt_nd.handle(
        "sentinel_flow", {"action": "run", "kit": "agent.crm", "name": "drop"}
    )["status"] == "unsupported"
    assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in tr_nd.calls)


def test_local_config_null_api_hardened_and_capabilities_none_override(tmp_path):
    # Capabilities with api.hardened=None must still consult local .sentinel/config.json
    caps = {
        "proposal.durable": True,
        "proposal.apply": True,
        "authoring.kit.reload": True,
        "api.hardened": None,
        "approval.native_review": False,
        "approval.legacy_evidence": True,
    }
    rt_hard, tr_hard, root_hard = _companion_runtime(tmp_path / "hard", caps, with_root=True)
    cfg_hard = root_hard / ".sentinel/config.json"
    cfg_hard.write_text(json.dumps({"api": {"hardened": True}}))
    cfg_hard.chmod(0o600)
    assert rt_hard.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})["status"] == (
        "approval_required"
    )
    assert rt_hard.handle(
        "sentinel_flow", {"action": "run", "kit": "agent.crm", "name": "drop"}
    )["status"] == "unsupported"
    assert not any(p.startswith("/hl/kt/") for _m, p, _pl, _oid in tr_hard.calls)

    # Local config with explicit hardened=None or absent api remains unhardened
    for label, body in (
        ("null_hardened", {"api": {"hardened": None}}),
        ("null_api", {"api": None}),
        ("empty_obj", {}),
    ):
        rt_ok, tr_ok, root_ok = _companion_runtime(tmp_path / label, caps, with_root=True)
        cfg_ok = root_ok / ".sentinel/config.json"
        cfg_ok.write_text(json.dumps(body))
        cfg_ok.chmod(0o600)
        res = rt_ok.handle("sentinel_kit", {"action": "reload", "kit": "agent.crm"})
        assert res["ok"] is True, (label, res)
        assert any(m == "POST" and p == "/hl/kt/agent/crm/rl" for m, p, _pl, _oid in tr_ok.calls)
