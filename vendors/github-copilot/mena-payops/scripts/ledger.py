#!/usr/bin/env python3
"""Reference idempotency + ordering guard for payment webhooks (SQLite, stdlib).

Why: gateways retry callbacks and deliver them out of order. A handler must
(1) apply each state change once and (2) never move a transaction backwards
(e.g. a late "pending" must not overwrite "paid").

Dedupe on (transaction id, derived state), NOT on transaction id alone: a
refund or void legitimately arrives later for the same payment.

Refunds are separate transactions in Paymob: the refund has its own id and a
parent_transaction, and the callback for the PARENT carries is_refunded=true.
Treat the child as a refund operation (dedupe on the child id), never as a new
payment. A second partial refund produces a new child id, while the parent's
(id, "refunded") pair repeats, so only the child id tells the two apart.

Every applied change also writes an outbox row in the same transaction, so a
crash between "state changed" and "downstream work queued" cannot lose the work.
A worker reads pending_outbox() and calls mark_sent().

This is a pattern to copy into your own datastore (use a UNIQUE constraint or
SELECT ... FOR UPDATE there). It is not meant to be a production database.
"""
import sqlite3
import threading

# Higher rank wins. A state may only move to a strictly higher rank.
STATE_RANK = {
    "pending": 0,
    "failed": 1,
    "authorized": 1,
    "paid": 2,
    "voided": 3,
    "refunded": 3,
}


def _flag(obj, key):
    return obj.get(key) in (True, "true", "True")


def is_child(obj):
    """True for a refund/void/capture operation that points at a parent payment."""
    return _flag(obj, "has_parent_transaction") or obj.get("parent_transaction") not in (None, "", False)


def derive_state(obj):
    """Heuristic mapping from Paymob boolean flags to a state name."""
    if _flag(obj, "is_refunded"):
        return "refunded"
    if _flag(obj, "is_voided"):
        return "voided"
    if _flag(obj, "pending"):
        return "pending"
    if _flag(obj, "success"):
        if _flag(obj, "is_auth") and not _flag(obj, "is_capture"):
            return "authorized"
        return "paid"
    return "failed"


class Ledger:
    def __init__(self, path=":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.Lock()
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS txn (id TEXT PRIMARY KEY, state TEXT NOT NULL, rank INTEGER NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS child_op (id TEXT PRIMARY KEY, parent TEXT, outcome TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS outbox ("
            "seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, ref TEXT NOT NULL, "
            "state TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0)"
        )

    def advance(self, txn_id, state):
        """Return 'applied', 'duplicate' or 'stale'."""
        rank = STATE_RANK[state]
        txn_id = str(txn_id)
        with self._lock:
            c = self._conn
            c.execute("BEGIN IMMEDIATE")
            try:
                row = c.execute("SELECT state, rank FROM txn WHERE id = ?", (txn_id,)).fetchone()
                if row is None:
                    c.execute("INSERT INTO txn (id, state, rank) VALUES (?, ?, ?)", (txn_id, state, rank))
                    self._enqueue(c, "txn", txn_id, state)
                    result = "applied"
                elif row[0] == state:
                    result = "duplicate"
                elif rank > row[1]:
                    c.execute("UPDATE txn SET state = ?, rank = ? WHERE id = ?", (state, rank, txn_id))
                    self._enqueue(c, "txn", txn_id, state)
                    result = "applied"
                else:
                    result = "stale"
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return result

    @staticmethod
    def _enqueue(conn, kind, ref, state):
        conn.execute("INSERT INTO outbox (kind, ref, state) VALUES (?, ?, ?)", (kind, ref, state))

    def record_child(self, child_id, parent_id, outcome):
        """Record one refund/void operation by its own id. Return 'applied' or 'duplicate'."""
        child_id = str(child_id)
        with self._lock:
            c = self._conn
            c.execute("BEGIN IMMEDIATE")
            try:
                if c.execute("SELECT 1 FROM child_op WHERE id = ?", (child_id,)).fetchone():
                    result = "duplicate"
                else:
                    c.execute(
                        "INSERT INTO child_op (id, parent, outcome) VALUES (?, ?, ?)",
                        (child_id, None if parent_id is None else str(parent_id), outcome),
                    )
                    self._enqueue(c, "child", child_id, outcome)
                    result = "applied"
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return result

    def handle(self, obj):
        """Route one Paymob callback `obj`. Return 'applied', 'duplicate' or 'stale'."""
        if isinstance(obj, dict):
            typ = obj.get("type")
            if typ is not None and typ != "TRANSACTION":
                raise ValueError("unsupported type: " + str(typ))
        if is_child(obj):
            outcome = "succeeded" if _flag(obj, "success") and not _flag(obj, "pending") else "not_succeeded"
            return self.record_child(obj.get("id"), obj.get("parent_transaction"), outcome)
        return self.advance(obj.get("id"), derive_state(obj))

    def pending_outbox(self, limit=100):
        with self._lock:
            rows = self._conn.execute(
                "SELECT seq, kind, ref, state FROM outbox WHERE sent = 0 ORDER BY seq LIMIT ?", (int(limit),)
            ).fetchall()
            return [dict(seq=r[0], kind=r[1], ref=r[2], state=r[3]) for r in rows]

    def mark_sent(self, seq):
        with self._lock:
            self._conn.execute("UPDATE outbox SET sent = 1 WHERE seq = ?", (int(seq),))

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def state_of(self, txn_id):
        with self._lock:
            row = self._conn.execute("SELECT state FROM txn WHERE id = ?", (str(txn_id),)).fetchone()
            return row[0] if row else None
