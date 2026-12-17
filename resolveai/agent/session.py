"""Local conversation capabilities and serialized checkpoint operations."""
import fcntl
import re
import secrets
import sqlite3
from collections.abc import Callable
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langsmith import tracing_context

from resolveai.agent.graph import MAX_MESSAGE, RECURSION_LIMIT, build_graph
from resolveai.agent.state import SessionIdentity
from resolveai.audit.events import for_thread
from resolveai.config import settings
from resolveai.customers.identity import exists
from resolveai.knowledge.index import Knowledge
from resolveai.llm.provider import ToolPlanner
from resolveai.llm.redaction import redact_input


class SessionDenied(ValueError):
    """The resume code is unavailable for the selected demo identity."""


class InterruptedTurn(RuntimeError):
    """A prior turn did not reach END and requires a conversation reset."""


class Conversations:
    def __init__(self, database: Path = settings.database, runtime: Path | None = None,
                 knowledge: Knowledge | None = None, planner: ToolPlanner | None = None):
        self.database = database
        self.planner = planner
        self.knowledge = knowledge if knowledge is not None else Knowledge()
        self.runtime = runtime if runtime is not None else database.parent / "workflow-v2"

    def private_file(self, name):
        path = self.runtime / name
        path.touch(mode=0o600, exist_ok=True)
        return path

    @contextmanager
    def storage(self):
        self.runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.private_file("workflow.lock").open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with closing(sqlite3.connect(self.private_file("sessions.sqlite3"), check_same_thread=False)) as db:
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        code_hash TEXT PRIMARY KEY,
                        customer TEXT NOT NULL,
                        thread TEXT NOT NULL UNIQUE,
                        conversation TEXT NOT NULL UNIQUE
                    );
                    CREATE TABLE IF NOT EXISTS workflow_events (
                        id INTEGER PRIMARY KEY,
                        turn TEXT NOT NULL UNIQUE,
                        thread TEXT NOT NULL,
                        event TEXT NOT NULL,
                        recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS workflow_events_thread ON workflow_events(thread, id);
                """)
                yield db

    @staticmethod
    def digest(code):
        if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", code):
            raise SessionDenied("Conversation unavailable")
        return sha256(code.encode()).hexdigest()

    def binding(self, db, actor, code):
        row = db.execute("SELECT thread, conversation FROM sessions WHERE code_hash = ? AND customer = ?",
                         (self.digest(code), actor.customer_id)).fetchone()
        if row is None:
            raise SessionDenied("Conversation unavailable")
        return row

    def new_binding(self, db, actor):
        code = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)",
                   (self.digest(code), actor.customer_id, uuid4().hex, uuid4().hex))
        return code

    def start(self, actor: SessionIdentity):
        if not exists(actor.customer_id, self.database):
            raise SessionDenied("Conversation unavailable")
        with self.storage() as db, db:
            return self.new_binding(db, actor)

    def reset(self, actor: SessionIdentity, code: str):
        self.active_customer(actor)
        with self.storage() as db, db:
            self.binding(db, actor, code)
            db.execute("DELETE FROM sessions WHERE code_hash = ?", (self.digest(code),))
            return self.new_binding(db, actor)

    def validate(self, actor: SessionIdentity, code: str):
        self.active_customer(actor)
        with self.storage() as db:
            self.binding(db, actor, code)

    def active_customer(self, actor: SessionIdentity):
        try:
            active = exists(actor.customer_id, self.database)
        except (sqlite3.Error, OSError):
            active = False
        if not active:
            raise SessionDenied("Conversation unavailable")

    @contextmanager
    def graph(self, actor, code):
        with self.storage() as db:
            thread, conversation = self.binding(db, actor, code)
            try:
                active = exists(actor.customer_id, self.database)
            except (sqlite3.Error, OSError):
                active = None
            if active is False:
                raise SessionDenied("Conversation unavailable")
            with closing(sqlite3.connect(self.private_file("checkpoints.sqlite3"), check_same_thread=False)) as cp:
                graph = build_graph(self.database, actor, db, SqliteSaver(cp), self.knowledge, self.planner)
                config = {"configurable": {"thread_id": thread}, "recursion_limit": RECURSION_LIMIT}
                with tracing_context(enabled=False):
                    yield graph, config, conversation

    def snapshot(self, actor: SessionIdentity, code: str):
        self.active_customer(actor)
        with self.graph(actor, code) as (graph, config, _):
            snapshot = graph.get_state(config)
            return snapshot.values, bool(snapshot.next)

    def submit(self, actor: SessionIdentity, code: str, message: str,
               on_stage: Callable[[str], None] | None = None):
        with self.graph(actor, code) as (graph, config, conversation):
            if graph.get_state(config).next:
                raise InterruptedTurn("Reset the conversation after an interrupted turn.")
            safe_message = (redact_input(message, code) if len(message) <= MAX_MESSAGE
                            else "[Message exceeded the supported length]")
            request = {
                "thread_id": config["configurable"]["thread_id"],
                "conversation_id": conversation, "turn_id": uuid4().hex,
                "input_too_long": len(message) > MAX_MESSAGE,
                "messages": [{"role": "user", "content": safe_message}],
            }
            if on_stage is None:
                return graph.invoke(request, config, durability="sync")
            for update in graph.stream(request, config, stream_mode="updates", durability="sync"):
                for node in update:
                    on_stage(node)
            return graph.get_state(config).values

    def events(self, actor: SessionIdentity, code: str):
        self.active_customer(actor)
        with self.storage() as db:
            thread, _ = self.binding(db, actor, code)
            return for_thread(db, thread)
