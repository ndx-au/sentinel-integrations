"""Single-use approvals from a host-verified human command principal only."""

import secrets
from dataclasses import dataclass
from time import time

from .journal import Journal
from .models import SentinelError


@dataclass(frozen=True)
class HumanPrincipal:
    requester: str
    approver: str
    channel: str = "cli"


class Approvals:
    def __init__(self, journal: Journal):
        self.journal = journal

    def challenge(self, row):
        code = secrets.token_hex(6)
        with self.journal.connect() as db:
            if (
                db.execute(
                    "UPDATE reviews SET challenge=?, deadline=? WHERE id=? AND intent=?",
                    (code, time() + 120, row["id"], row["intent_digest"]),
                ).rowcount
                != 1
            ):
                raise SentinelError("denied", "No frozen review")
        return code

    def approve(self, op_id: str, principal: HumanPrincipal | None, *, ttl: int = 300, code=None):
        if (
            not isinstance(principal, HumanPrincipal)
            or not principal.approver
            or principal.requester == principal.approver
        ):
            raise SentinelError("denied", "Verified human command context required")
        row = self.journal.get(op_id)
        if row["requester"] != principal.requester or row["state"] != "planned":
            raise SentinelError("denied", "Approval requester or operation state mismatch")
        with self.journal.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if (
                code is not None
                and db.execute(
                    "UPDATE reviews SET challenge=NULL WHERE id=? AND challenge=? AND deadline>?",
                    (op_id, code, time()),
                ).rowcount
                != 1
            ):
                raise SentinelError("denied", "Invalid or expired operator challenge")
            if (
                db.execute(
                    "INSERT INTO approvals VALUES (?,?,?,?,?,?,?,0) "
                    "ON CONFLICT(operation_id) DO NOTHING",
                    (
                        op_id,
                        row["requester"],
                        row["target"],
                        row["digest"],
                        row["revision"],
                        time() + min(max(ttl, 1), 600),
                        principal.approver,
                    ),
                ).rowcount
                != 1
            ):
                raise SentinelError("denied", "Already approved")
            db.execute("UPDATE reviews SET channel=? WHERE id=?", (principal.channel, op_id))

    def consume(self, row: dict, *, requester: str, target: str, digest: str, revision: str):
        with self.journal.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            changed = db.execute(
                """UPDATE approvals SET used=1 WHERE operation_id=?
                AND requester=? AND target=? AND digest=? AND revision=? AND expiry>?
                AND used=0 AND EXISTS (SELECT 1 FROM operations WHERE id=? AND state='planned')""",
                (row["id"], requester, target, digest, revision, time(), row["id"]),
            ).rowcount
            if changed != 1:
                raise SentinelError(
                    "approval_required", "Approval missing, expired, changed or used"
                )
            db.execute("UPDATE operations SET state='authorized' WHERE id=?", (row["id"],))

            return dict(
                db.execute(
                    "SELECT approver,expiry,channel FROM approvals LEFT JOIN reviews "
                    "ON id=operation_id "
                    "WHERE operation_id=?",
                    (row["id"],),
                ).fetchone()
            )

    def deny(self, op_id: str, principal: HumanPrincipal | None):
        row = self.journal.get(op_id)
        if not isinstance(principal, HumanPrincipal) or row["requester"] != principal.requester:
            raise SentinelError("denied", "Verified human command context required")
        self.journal.transition(op_id, "failed", evidence="human denied")
