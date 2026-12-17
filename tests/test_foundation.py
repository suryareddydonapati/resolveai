import sqlite3
from contextlib import closing
from typing import TypedDict

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from resolveai.api.main import create_app
from resolveai.config import Settings
from resolveai.db.store import initialize, inventory, reader
from resolveai.orders.queries import items, list_orders


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test space.sqlite3"
    initialize(path)
    return path


def test_seed(db, tmp_path):
    expected = dict(customers=4, orders=6, order_items=9, support_tickets=3,
                    action_proposals=0, approval_decisions=0, audit_events=0)
    before = db.read_bytes()
    assert initialize(db) == expected
    assert db.read_bytes() == before
    second = tmp_path / "second.db"
    assert initialize(second) == expected
    with reader(db) as a, reader(second) as b:
        assert list(a.iterdump()) == list(b.iterdump())
        assert a.execute("PRAGMA user_version").fetchone()[0] == 1
        assert a.execute("PRAGMA foreign_key_check").fetchall() == []
        assert all(row[0].endswith("@example.invalid") for row in a.execute("SELECT email FROM customers"))


def test_order_values(db):
    assert {o["id"]: o["total_paise"] for o in list_orders(db)} == {
        "R-1001": 169700, "R-1002": 129950, "R-1003": 39900,
        "R-1004": 74700, "R-1005": 249700, "R-1006": 89800}
    assert len(items("R-1005", db)) == 2
    assert items("' OR 1=1 --", db) == []


def test_read_only(db):
    with reader(db) as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM orders")


@pytest.mark.parametrize("query", [
    "UPDATE orders SET customer_id='missing'",
    "UPDATE orders SET status='unknown'",
    "UPDATE orders SET placed_on='2026-02-31'",
    "UPDATE order_items SET quantity=0",
    "UPDATE order_items SET unit_paise=-1",
    "INSERT INTO approval_decisions(id,proposal_id,reviewer,decision) VALUES('1','x','a','approved')",
])
def test_constraints(db, query):
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(query)


@pytest.mark.parametrize("query", ["ALTER TABLE orders RENAME COLUMN status TO typo",
                                   "PRAGMA user_version=2", "DELETE FROM order_items",
                                   "UPDATE orders SET customer_id='missing'"])
def test_refuse_invalid_store(db, query):
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute(query)
    before = db.read_bytes()
    with pytest.raises(ValueError):
        initialize(db)
    assert TestClient(create_app(db)).get("/ready").status_code == 503
    assert db.read_bytes() == before


def test_api(tmp_path):
    path = tmp_path / "absent.db"
    with TestClient(create_app(path)) as client:
        assert client.get("/health").json() == {"status": "ok", "version": "0.4.0"}
        assert client.get("/ready").status_code == 503
        assert not path.exists()
        initialize(path)
        assert client.get("/ready").json() == {"status": "ready"}
        assert client.post("/ready").status_code == 405
        path.write_bytes(b"broken")
        assert client.get("/ready").status_code == 503


def test_settings():
    config = Settings()
    assert config.approval_required and config.simulated and not config.external_apis
    for key in ("external_apis", "simulated", "approval_required"):
        with pytest.raises(ValidationError):
            Settings(**{key: not getattr(config, key)})
    with pytest.raises(ValidationError):
        config.simulated = False


def test_langgraph(monkeypatch):
    for key in ("LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING", "LANGCHAIN_TRACING"):
        monkeypatch.setenv(key, "false")
    from langgraph.graph import START, END, StateGraph

    class State(TypedDict):
        count: int

    builder = StateGraph(State)
    builder.add_node("increment", lambda state: {"count": state["count"] + 1})
    builder.add_edge(START, "increment")
    builder.add_edge("increment", END)
    assert builder.compile().invoke({"count": 1}) == {"count": 2}


def test_streamlit(db, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from resolveai.agent import session
    from resolveai.db import store

    original_init = session.Conversations.__init__
    monkeypatch.setattr(session.Conversations, "__init__", lambda self: original_init(self, db))
    monkeypatch.setattr(store, "inventory", lambda: inventory(db))
    monkeypatch.setattr(store, "reader", lambda path=db: reader(path))
    ui = AppTest.from_file("../resolveai/frontend/app.py", default_timeout=20).run()
    assert not ui.exception and ui.metric[1].value == "6"
    assert len(ui.radio(key="workspace_section").options) == 10
    ui.radio(key="workspace_section").set_value("Order Management").run()
    assert ui.selectbox(key="inspect_order").options == ["R-1004", "R-1001"]
    ui.selectbox(key="demo_customer_picker").select("C04").run()
    ui.selectbox(key="order_status_filter").select("processing").run()
    assert ui.selectbox(key="inspect_order").options == ["R-1005"]
    assert not ui.exception and ui.metric[0].value == "₹2,497.00"
    ui.radio(key="workspace_section").set_value("Help Center").run()
    assert not ui.exception and ui.code
    ui.radio(key="workspace_section").set_value("Knowledge Base").run()
    assert not ui.exception and any("Warranty conditions" in exp.label for exp in ui.expander)
    ui.radio(key="workspace_section").set_value("Customer Support Chat").run()
    next(button for button in ui.button if button.label == "Start conversation").click().run()
    ui.chat_input[0].set_value("Status R-1005").run()
    assert not ui.exception and ui.chat_message[1].text[0].value == "R-1005 is processing."
    ui.radio(key="workspace_section").set_value("Agent Workflow Inspector").run()
    assert not ui.exception and "lookup" in ui.text[0].value and "[redacted]" in ui.json[0].value
    ui.radio(key="workspace_section").set_value("Audit Logs").run()
    assert not ui.exception and '"status": "completed"' in ui.json[0].value
    ui.selectbox(key="demo_customer_picker").select("C01").run()
    assert not ui.exception and not ui.json
