"""Streamlit checks for the customer to reviewer demonstration."""
import pytest
from streamlit.testing.v1 import AppTest

from resolveai.agent.session import Conversations, SessionDenied
from resolveai.agent.state import SessionIdentity
from resolveai.approvals.service import Approvals
from resolveai.db.store import initialize


@pytest.fixture
def demo(tmp_path, monkeypatch):
    database = tmp_path / "business.sqlite3"
    initialize(database)
    original = Conversations.__init__
    monkeypatch.setattr(Conversations, "__init__", lambda self: original(self, database))
    service = Conversations()
    reviewer = Approvals(service).setup_reviewer()
    return service, reviewer


def test_customer_review_status_is_scoped(demo):
    service, reviewer = demo
    approvals = Approvals(service)
    dev = SessionIdentity("C04")
    mira = SessionIdentity("C01")
    code = service.start(dev)
    from resolveai.approvals.service import ActionRequest

    proposal = approvals.propose(dev, code, ActionRequest(
        action="cancel_order", order_id="R-1005", request_key="ui-scope-check"
    ))
    assert approvals.list_for_customer(dev, code) == [{
        "id": proposal, "order_id": "R-1005", "action": "cancel_order", "status": "pending"
    }]
    with pytest.raises(SessionDenied):
        approvals.list_for_customer(mira, code)
    assert approvals.list_for_customer(mira, service.start(mira)) == []


def test_chat_to_human_review_to_simulated_execution(demo):
    service, reviewer = demo
    app = AppTest.from_file("../resolveai/frontend/app.py", default_timeout=30).run()
    app.radio(key="workspace_section").set_value("Customer Support Chat").run()
    app.selectbox(key="demo_customer_picker").set_value("C04").run()
    next(button for button in app.button if button.label == "Start conversation").click().run()
    app.chat_input[0].set_value("Can I cancel R-1005?").run()
    assert not app.exception
    assert "SYN-CAN-01" in app.chat_message[1].text[0].value
    next(button for button in app.button if button.label == "Request review for R-1005").click().run()
    assert not app.exception
    assert len(Approvals(service).list_for_reviewer(reviewer)) == 1
    app.radio(key="workspace_section").set_value("Human Approval Center").run()
    app.text_input(key="reviewer_code").set_value(reviewer).run()
    assert not app.exception
    next(button for button in app.button if button.label == "Approve").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Execute simulated action").click().run()
    assert not app.exception
    app.radio(key="workspace_section").set_value("Customer Support Chat").run()
    assert not app.exception
    assert any("cancel order · executed" in item.value for item in app.text)
    with service.storage() as db:
        assert db.execute("SELECT count(*) FROM simulated_action_ledger").fetchone()[0] == 1
    from resolveai.tools.order_read import owned_order
    assert owned_order("C04", "R-1005", service.database)["status"] == "processing"
