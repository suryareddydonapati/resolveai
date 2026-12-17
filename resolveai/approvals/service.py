"""Local human review and idempotent simulated action ledger."""
import hmac
import secrets
import sqlite3
from datetime import date, datetime, timezone
from hashlib import sha256
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from resolveai.agent.session import Conversations, SessionDenied
from resolveai.agent.state import SessionIdentity
from resolveai.tools.order_read import owned_order


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["cancel_order", "refund_order"]
    order_id: str = Field(pattern=r"^R-[0-9]{4}$")
    request_key: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class ReviewDenied(ValueError):
    pass


SCHEMA = """
CREATE TABLE IF NOT EXISTS reviewer_credentials (
    id INTEGER PRIMARY KEY CHECK (id=1), code_hash TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS simulated_proposals (
    id TEXT PRIMARY KEY, customer TEXT NOT NULL, order_id TEXT NOT NULL,
    action TEXT NOT NULL CHECK(action IN ('cancel_order','refund_order')),
    request_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','executed')),
    order_status TEXT NOT NULL, created_at TEXT NOT NULL,
    reviewed_at TEXT, executed_at TEXT
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS active_simulated_action
ON simulated_proposals(customer,order_id,action)
WHERE status IN ('pending','approved','executed');
CREATE TABLE IF NOT EXISTS simulated_action_ledger (
    proposal_id TEXT PRIMARY KEY REFERENCES simulated_proposals(id),
    action TEXT NOT NULL, order_id TEXT NOT NULL, recorded_at TEXT NOT NULL
) STRICT;
CREATE TABLE IF NOT EXISTS approval_events (
    id INTEGER PRIMARY KEY, proposal_id TEXT NOT NULL, event TEXT NOT NULL,
    recorded_at TEXT NOT NULL
) STRICT;
"""


def now():
    return datetime.now(timezone.utc).isoformat()


class Approvals:
    def __init__(self, conversations: Conversations):
        self.conversations = conversations

    def setup_reviewer(self):
        """Return a secret once, only when no reviewer has been provisioned."""
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            if db.execute("SELECT 1 FROM reviewer_credentials WHERE id=1").fetchone():
                raise ReviewDenied("Reviewer already configured")
            secret = secrets.token_urlsafe(32)
            with db:
                db.execute("INSERT INTO reviewer_credentials VALUES (1,?)",
                           (sha256(secret.encode()).hexdigest(),))
            return secret

    @staticmethod
    def reviewer(db, secret):
        row = db.execute("SELECT code_hash FROM reviewer_credentials WHERE id=1").fetchone()
        if not row or not isinstance(secret, str) or not hmac.compare_digest(
            row[0], sha256(secret.encode()).hexdigest()
        ):
            raise ReviewDenied("Reviewer credential unavailable")

    def propose(self, actor: SessionIdentity, conversation_code: str, request: ActionRequest):
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            self.conversations.binding(db, actor, conversation_code)
            order = owned_order(actor.customer_id, request.order_id, self.conversations.database)
            if order is None:
                raise SessionDenied("Order unavailable")
            if request.action == "cancel_order" and order["status"] != "processing":
                raise ReviewDenied("Cancellation proposal requires a processing order")
            if request.action == "refund_order" and (
                order["status"] != "delivered"
                or (date.today() - date.fromisoformat(order["placed_on"])).days > 30
            ):
                raise ReviewDenied("Refund proposal requires a delivered order within 30 days")
            existing = db.execute("SELECT id,customer,order_id,action FROM simulated_proposals WHERE request_key=?",
                                  (request.request_key,)).fetchone()
            if existing:
                if tuple(existing[1:]) != (actor.customer_id, request.order_id, request.action):
                    raise ReviewDenied("Request key already used")
                return existing[0]
            proposal_id = uuid4().hex
            try:
                with db:
                    db.execute("""INSERT INTO simulated_proposals
                        (id,customer,order_id,action,request_key,status,order_status,created_at)
                        VALUES (?,?,?,?,?,'pending',?,?)""",
                        (proposal_id, actor.customer_id, request.order_id, request.action,
                         request.request_key, order["status"], now()))
                    db.execute("INSERT INTO approval_events(proposal_id,event,recorded_at) VALUES (?,?,?)",
                               (proposal_id, "proposed", now()))
            except sqlite3.IntegrityError as exc:
                raise ReviewDenied("An active proposal already exists") from exc
            return proposal_id

    def list_for_reviewer(self, secret):
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            self.reviewer(db, secret)
            return [dict(zip(("id", "customer", "order_id", "action", "status", "order_status"), row))
                    for row in db.execute("""SELECT id,customer,order_id,action,status,order_status
                    FROM simulated_proposals ORDER BY created_at DESC""")]

    def list_for_customer(self, actor: SessionIdentity, conversation_code: str):
        self.conversations.active_customer(actor)
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            self.conversations.binding(db, actor, conversation_code)
            return [dict(zip(("id", "order_id", "action", "status"), row))
                    for row in db.execute("""SELECT id,order_id,action,status
                    FROM simulated_proposals WHERE customer=? ORDER BY created_at DESC""",
                    (actor.customer_id,))]

    def decide(self, proposal_id, secret, decision: Literal["approved", "rejected"]):
        if decision not in ("approved", "rejected"):
            raise ValueError("Invalid decision")
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            self.reviewer(db, secret)
            with db:
                changed = db.execute("""UPDATE simulated_proposals SET status=?, reviewed_at=?
                    WHERE id=? AND status='pending'""", (decision, now(), proposal_id)).rowcount
                if changed != 1:
                    raise ReviewDenied("Proposal is unavailable for review")
                db.execute("INSERT INTO approval_events(proposal_id,event,recorded_at) VALUES (?,?,?)",
                           (proposal_id, decision, now()))

    def execute(self, proposal_id, secret):
        """Explicit second human step. Writes only to the simulation ledger."""
        with self.conversations.storage() as db:
            db.executescript(SCHEMA)
            self.reviewer(db, secret)
            row = db.execute("""SELECT customer,order_id,action,order_status,status
                FROM simulated_proposals WHERE id=?""", (proposal_id,)).fetchone()
            if not row or row[4] != "approved":
                raise ReviewDenied("Approved proposal required")
            order = owned_order(row[0], row[1], self.conversations.database)
            if order is None or order["status"] != row[3]:
                raise ReviewDenied("Order changed since proposal")
            if row[2] == "refund_order" and (
                order["status"] != "delivered"
                or (date.today() - date.fromisoformat(order["placed_on"])).days > 30
            ):
                raise ReviewDenied("Refund eligibility changed since proposal")
            with db:
                changed = db.execute("""UPDATE simulated_proposals SET status='executed', executed_at=?
                    WHERE id=? AND status='approved'""", (now(), proposal_id)).rowcount
                if changed != 1:
                    raise ReviewDenied("Approved proposal required")
                db.execute("INSERT INTO simulated_action_ledger VALUES (?,?,?,?)",
                           (proposal_id, row[2], row[1], now()))
                db.execute("INSERT INTO approval_events(proposal_id,event,recorded_at) VALUES (?,?,?)",
                           (proposal_id, "simulated_execution", now()))
