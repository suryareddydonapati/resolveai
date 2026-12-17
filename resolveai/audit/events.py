import json
import sqlite3


def record(db: sqlite3.Connection, state: dict):
    payload = {
        "turn": state["turn_id"],
        "status": state["status"],
        "intent": state["intent"],
        "nodes": state["executed_nodes"],
        "routes": state["routes"],
        "errors": state["errors"],
        "latency_ms": state["latency_ms"],
        "evidence_status": state.get("evidence_status", "not_requested"),
        "routing_source": state.get("planner", {}).get("source", "deterministic"),
        "planner_status": state.get("planner", {}).get("status"),
        "fallback": state.get("fallback"),
        "executed_tools": [step["tool"] for step in state.get("tool_steps", [])],
        "retrieval_ms": state.get("retrieval_ms"),
        "citations": [f"{item['id']}@{item['version']}" for item in state.get("policy_evidence", [])],
    }
    with db:
        db.execute(
            "INSERT OR IGNORE INTO workflow_events(turn, thread, event) VALUES (?, ?, ?)",
            (state["turn_id"], state["thread_id"], json.dumps(payload)),
        )


def for_thread(db: sqlite3.Connection, thread: str):
    return [{"recorded_at": timestamp, **json.loads(event)} for timestamp, event in db.execute("""
        SELECT recorded_at, event FROM workflow_events WHERE thread = ? ORDER BY id DESC LIMIT 100
    """, (thread,))]
