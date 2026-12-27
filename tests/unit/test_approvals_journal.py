import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.commands import command
from ndx_sentinel.journal import Journal
from ndx_sentinel.models import SentinelError


@pytest.fixture
def planned(tmp_path):
    journal = Journal(tmp_path / "journal.sqlite3")
    row = journal.plan("alice", "personal", "store.drop", {"name": "quotes"}, "revision-1")
    return journal, row


def consume(approvals, row, **changes):
    fields = {
        "requester": row["requester"],
        "target": row["target"],
        "digest": row["digest"],
        "revision": row["revision"],
        **changes,
    }
    approvals.consume(row, **fields)


def test_single_use_and_restart(planned):
    journal, row = planned
    Approvals(journal).approve(row["id"], HumanPrincipal("alice", "human"))
    approvals = Approvals(Journal(journal.path))
    consume(approvals, row)
    assert journal.get(row["id"])["state"] == "authorized"
    with pytest.raises(SentinelError):
        consume(approvals, row)


@pytest.mark.parametrize("field", ["requester", "target", "digest", "revision"])
def test_approval_tampering(planned, field):
    journal, row = planned
    approvals = Approvals(journal)
    approvals.approve(row["id"], HumanPrincipal("alice", "human"))
    with pytest.raises(SentinelError, match="missing, expired, changed or used"):
        consume(approvals, row, **{field: "tampered"})


def test_expiry(planned):
    journal, row = planned
    approvals = Approvals(journal)
    approvals.approve(row["id"], HumanPrincipal("alice", "human"))
    with journal.connect() as db:
        db.execute("UPDATE approvals SET expiry=0")
    with pytest.raises(SentinelError):
        consume(approvals, row)


@pytest.mark.parametrize("principal", [None, {"verified": True}, "human"])
def test_model_cannot_mint_approval(planned, principal):
    journal, row = planned
    with pytest.raises(SentinelError, match="Verified human"):
        Approvals(journal).approve(row["id"], principal)


def test_concurrent_consumption(planned):
    journal, row = planned
    approvals = Approvals(journal)
    approvals.approve(row["id"], HumanPrincipal("alice", "human"))

    def attempt(_):
        try:
            consume(approvals, row)
            return True
        except SentinelError:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt, range(8))) == 1


def test_journal_unknown_outcome_requires_matching_evidence(planned):
    journal, row = planned
    for state in ("authorized", "dispatched", "unknown_outcome"):
        journal.transition(row["id"], state, execution_id="ex-1")
    with pytest.raises(SentinelError):
        journal.reconcile(row["id"], {"id": "ex-other", "status": "completed"})
    assert (
        journal.reconcile(row["id"], {"id": "ex-1", "status": "completed"})["state"] == "confirmed"
    )
    with pytest.raises(SentinelError):
        journal.transition(row["id"], "dispatched")


def test_no_approval_through_tool_or_unverified_command(runtime):
    result = runtime.handle("sentinel_store", {"action": "approve", "operation_id": "op_fake"})
    assert result["status"] == "denied"
    row = runtime.journal.plan("session-a", "personal", "store.drop", {}, "revision")
    result = json.loads(
        command(runtime, "sentinel-approve")(
            row["id"], session_id="session-a", platform="telegram", source={"verified": True}
        )
    )
    assert result["status"] == "denied"


def test_human_command_approves_without_dispatch(runtime):
    row = runtime.journal.plan("session-a", "personal", "store.drop", {}, "revision")
    runtime.journal.freeze(row, row["digest"], "C3", runtime.profile_id())
    runtime.human_verifier = lambda **kw: HumanPrincipal(kw["requester"], "verified-test-human")
    result = json.loads(
        command(runtime, "sentinel-approve")(
            row["id"], session_id="session-a", platform="qualified-test"
        )
    )
    assert result["ok"] and result["dispatched"] is False
    assert runtime.journal.get(row["id"])["state"] == "planned"


def test_unknown_journal_transition(planned):
    journal, row = planned
    with pytest.raises(SentinelError):
        journal.transition(row["id"], "confirmed")
