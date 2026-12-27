"""Durable, monotone journal. A dispatched mutation is never automatically replayed."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import time
import uuid
from pathlib import Path

from .models import SentinelError, canonical, digest
from .profile import private

TRANSITIONS = {
    "planned": {"authorized", "failed"},
    "authorized": {"dispatched", "failed"},
    "dispatched": {"confirmed", "failed", "unknown_outcome"},
    "unknown_outcome": {"confirmed", "failed"},
    "confirmed": set(),
    "failed": set(),
}


class Journal:
    def __init__(self, path: Path):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(path.parent, 0o700, stat.S_ISDIR)
        os.close(os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600))
        private(path, 0o600, stat.S_ISREG)
        self.path = path
        self._init()

    def _init(self):
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS operations (
                id TEXT PRIMARY KEY, requester TEXT NOT NULL, target TEXT NOT NULL,
                operation TEXT NOT NULL, args TEXT NOT NULL, digest TEXT NOT NULL,
                revision TEXT NOT NULL, state TEXT NOT NULL, execution_id TEXT,
                evidence TEXT, created REAL NOT NULL,
                proposal_id TEXT, approval_mode TEXT)""")
            cols = {row["name"] for row in db.execute("PRAGMA table_info(operations)").fetchall()}
            if "proposal_id" not in cols:
                db.execute("ALTER TABLE operations ADD COLUMN proposal_id TEXT")
            if "approval_mode" not in cols:
                db.execute("ALTER TABLE operations ADD COLUMN approval_mode TEXT")
            db.execute("""CREATE TABLE IF NOT EXISTS approvals (
                operation_id TEXT PRIMARY KEY REFERENCES operations(id),
                requester TEXT NOT NULL, target TEXT NOT NULL, digest TEXT NOT NULL,
                revision TEXT NOT NULL, expiry REAL NOT NULL, approver TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS reviews(
                id TEXT PRIMARY KEY REFERENCES operations(id), intent TEXT, class TEXT,
                profile TEXT, challenge TEXT, deadline REAL, channel TEXT)""")

    def freeze(self, row, intent, consequence, profile):
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO reviews(id,intent,class,profile) VALUES(?,?,?,?)",
                (row["id"], intent, consequence, profile),
            )
        frozen = self.get(row["id"])
        if (frozen["intent_digest"], frozen["class"], frozen["profile"]) != (
            intent,
            consequence,
            profile,
        ):
            raise SentinelError("conflict", "INTENT_CONFLICT The reviewed action changed")
        return frozen

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def plan(self, requester: str, target: str, operation: str, args: dict, revision: str):
        op_id = "op_" + uuid.uuid4().hex
        with self.connect() as db:
            db.execute(
                """INSERT INTO operations (
                    id, requester, target, operation, args, digest, revision,
                    state, execution_id, evidence, created, proposal_id, approval_mode
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    op_id,
                    requester,
                    target,
                    operation,
                    canonical(args),
                    digest(args),
                    revision,
                    "planned",
                    None,
                    None,
                    time.time(),
                    None,
                    None,
                ),
            )
        return self.get(op_id)

    def attach_proposal(
        self, operation_id: str, proposal_id: str, approval_mode: str = "companion_native"
    ) -> dict:
        with self.connect() as db:
            cur = db.execute(
                "UPDATE operations SET proposal_id=?, approval_mode=? WHERE id=?",
                (proposal_id, approval_mode, operation_id),
            )
            if cur.rowcount == 0:
                raise SentinelError("denied", "Unknown operation")
        return self.get(operation_id)

    def find_by_proposal(self, proposal_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT id FROM operations WHERE proposal_id=?", (proposal_id,)
            ).fetchone()
        if row is None:
            return None
        return self.get(row["id"])

    def list_pending(self) -> list[dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT id FROM operations WHERE state NOT IN ('confirmed', 'failed') "
                "ORDER BY created ASC"
            ).fetchall()
        return [self.get(row["id"]) for row in rows]

    def get(self, op_id: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM operations WHERE id=?", (op_id,)).fetchone()
        if row is None:
            raise SentinelError("denied", "Unknown operation")
        result = dict(row)
        result["args"] = json.loads(result["args"])
        with self.connect() as db:
            review = db.execute(
                "SELECT intent AS intent_digest,class,profile FROM reviews WHERE id=?", (op_id,)
            ).fetchone()
        result.update(dict(review) if review else {"intent_digest": result["digest"]})
        return result

    def transition(self, op_id: str, state: str, *, execution_id=None, evidence=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT state FROM operations WHERE id=?", (op_id,)).fetchone()
            if row is None or state not in TRANSITIONS[row["state"]]:
                raise SentinelError("conflict", "Invalid or already claimed journal transition")
            db.execute(
                "UPDATE operations SET state=?, execution_id=COALESCE(?,execution_id), "
                "evidence=COALESCE(?,evidence) WHERE id=?",
                (state, execution_id, evidence, op_id),
            )

    def reconcile(self, op_id: str, execution: dict):
        row = self.get(op_id)
        if not row["execution_id"] or execution.get("id") != row["execution_id"]:
            raise SentinelError("conflict", "Execution evidence does not match operation")
        status = str(execution.get("status", "")).lower()
        if status in {"completed", "success", "succeeded"}:
            self.transition(op_id, "confirmed", evidence="execution lookup")
        elif status in {"failed", "cancelled"}:
            self.transition(op_id, "failed", evidence="execution lookup")
        return self.get(op_id)
