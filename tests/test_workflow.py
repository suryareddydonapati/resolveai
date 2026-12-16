import json
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest
from langgraph.errors import GraphRecursionError

from resolveai.agent.graph import RECURSION_LIMIT
from resolveai.agent.session import Conversations, InterruptedTurn, SessionDenied
from resolveai.agent.state import SessionIdentity
from resolveai.db.store import initialize
from resolveai.evaluation.__main__ import matches
from resolveai.evaluation.scenarios import CASES
from resolveai.tools import order_read

MIRA = SessionIdentity("C01")
ARUN = SessionIdentity("C02")


@pytest.fixture
def service(tmp_path):
    database = tmp_path / "business.sqlite3"
    initialize(database)
    return Conversations(database)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.label)
def test_labelled_workflow(service, case):
    actor = SessionIdentity(case.customer)
    code = service.start(actor)
    if case.previous:
        service.submit(actor, code, case.previous)
    state = service.submit(actor, code, case.message)
    assert matches(case, state)
    assert state["executed_nodes"][-1] == "audit"
    assert not service.snapshot(actor, code)[1]


def test_restart_in_fresh_process(service):
    code = service.start(MIRA)
    original = service.submit(MIRA, code, "Order total")
    program = """
import json, sys
from pathlib import Path
from resolveai.agent.session import Conversations, SessionIdentity
service = Conversations(Path(sys.argv[1]))
code = sys.stdin.read()
actor = SessionIdentity("C01")
recovered, pending = service.snapshot(actor, code)
assert recovered["pending_intent"] == "total" and not pending
updated = service.submit(actor, code, "R-1001")
print(json.dumps(updated))
"""
    run = subprocess.run([sys.executable, "-c", program, str(service.database)],
                         input=code, text=True, capture_output=True, check=True, timeout=15)
    recovered = json.loads(run.stdout)
    assert recovered["thread_id"] == original["thread_id"]
    assert recovered["conversation_id"] == original["conversation_id"]
    assert recovered["messages"][:2] == original["messages"]
    assert len(recovered["messages"]) == 4
    assert "₹1,697.00" in recovered["final_response"]
    assert len(service.events(MIRA, code)) == 2


def test_sessions_isolate_and_reset(service):
    one, two, other = service.start(MIRA), service.start(MIRA), service.start(ARUN)
    state = service.submit(MIRA, one, "Status R-1001")
    assert service.snapshot(MIRA, two) == ({}, False)
    assert service.snapshot(ARUN, other) == ({}, False)
    for operation in (service.snapshot, service.events, service.validate, service.reset):
        with pytest.raises(SessionDenied):
            operation(ARUN, one)
    with pytest.raises(SessionDenied):
        service.submit(ARUN, one, "R-1001")
    with pytest.raises(SessionDenied):
        service.snapshot(MIRA, state["thread_id"])
    reset = service.reset(MIRA, one)
    assert service.snapshot(MIRA, reset) == ({}, False)
    assert not service.events(MIRA, reset)
    with pytest.raises(SessionDenied):
        service.snapshot(MIRA, one)


def test_scope_and_audit_redaction(service):
    before = service.database.read_bytes()
    code = service.start(MIRA)
    state = service.submit(MIRA, code, "List my orders")
    assert {order["id"] for order in state["tool_result"]["orders"]} == {"R-1001", "R-1004"}
    foreign = service.submit(MIRA, code, "Status R-1002")
    absent = service.submit(MIRA, code, "Status R-9999")
    assert foreign["final_response"] == absent["final_response"]
    assert foreign["tool_result"] == absent["tool_result"] == {"available": False}
    assert foreign["routes"] == [
        {"from": "authorize", "to": "classify"},
        {"from": "classify", "to": "extract"},
        {"from": "extract", "to": "lookup"},
        {"from": "lookup", "to": "compose"},
    ]
    events = service.events(MIRA, code)
    assert len(events) == 3 and events[0]["nodes"] == absent["executed_nodes"]
    assert events[0]["latency_ms"] >= 0
    serialized = json.dumps(events)
    assert all(value not in serialized for value in (code, "R-1002", "R-9999", "C01", "Mira"))
    assert service.database.read_bytes() == before


def test_bounded_and_interrupted(service):
    code = service.start(MIRA)
    stages = []
    state = service.submit(MIRA, code, "Status R-1001", on_stage=stages.append)
    assert stages == state["executed_nodes"]
    assert len(state["executed_nodes"]) == len(set(state["executed_nodes"])) == 7 < RECURSION_LIMIT
    with service.graph(MIRA, code) as (graph, config, _):
        config["recursion_limit"] = 1
        with pytest.raises(GraphRecursionError):
            graph.invoke({"messages": [{"role": "user", "content": "list my orders"}]}, config,
                         durability="sync")
    assert service.snapshot(MIRA, code)[1]
    with pytest.raises(InterruptedTurn):
        service.submit(MIRA, code, "R-1001")
    assert service.snapshot(MIRA, service.reset(MIRA, code)) == ({}, False)


def test_tool_failure_is_safe(service, monkeypatch):
    def broken(*args):
        raise sqlite3.OperationalError("private/path")

    monkeypatch.setattr(order_read, "owned_order", broken)
    code = service.start(MIRA)
    state = service.submit(MIRA, code, "Status R-1001")
    assert state["status"] == "error" and state["errors"] == ["order_lookup_failed"]
    assert state["tool_result"] == {}
    assert "private/path" not in json.dumps(state)
    assert service.events(MIRA, code)[0]["status"] == "error"


def test_missing_database_and_invalid_identity(service):
    code = service.start(MIRA)
    with pytest.raises(SessionDenied):
        service.start(SessionIdentity("missing"))
    with closing(sqlite3.connect(service.database)) as db, db:
        db.execute("DELETE FROM customers WHERE id='C01'")
    denied = service.submit(MIRA, code, "List my orders")
    assert denied["errors"] == ["invalid_session_identity"]
    assert "lookup" not in denied["executed_nodes"]
    service.database.unlink()
    failure = service.submit(MIRA, code, "Status R-1001")
    assert failure["errors"] == ["database_unavailable"]
    assert failure["status"] == "error" and "lookup" not in failure["executed_nodes"]
    assert not service.database.exists()


def test_concurrent_turns_are_serialized(service):
    from concurrent.futures import ThreadPoolExecutor

    code = service.start(MIRA)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda msg: service.submit(MIRA, code, msg), ("Status R-1001", "Items R-1004")))
    assert {result["status"] for result in outcomes} == {"completed"}
    state, pending = service.snapshot(MIRA, code)
    assert not pending and len(state["messages"]) == 4 and len(service.events(MIRA, code)) == 2
