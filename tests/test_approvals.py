from concurrent.futures import ThreadPoolExecutor
from datetime import date
import sqlite3

import pytest

from resolveai.agent.session import Conversations, SessionDenied
from resolveai.agent.state import SessionIdentity
from resolveai.approvals.service import ActionRequest, Approvals, ReviewDenied
from resolveai.db.store import initialize


@pytest.fixture
def setup(tmp_path):
    business = tmp_path / "business.sqlite3"
    initialize(business)
    conversations = Conversations(business)
    approvals = Approvals(conversations)
    reviewer = approvals.setup_reviewer()
    customer = SessionIdentity("C04")
    code = conversations.start(customer)
    return business, conversations, approvals, reviewer, customer, code


def request(key="first", order="R-1005", action="cancel_order"):
    return ActionRequest(action=action, order_id=order, request_key=key)


def test_explicit_review_and_exactly_once_simulation(setup):
    business, conversations, approvals, reviewer, customer, code = setup
    before = business.read_bytes()
    proposal = approvals.propose(customer, code, request())
    assert approvals.propose(customer, code, request()) == proposal
    with pytest.raises(ReviewDenied):
        approvals.propose(customer, code, request("second"))
    with pytest.raises(ReviewDenied):
        approvals.execute(proposal, reviewer)
    with pytest.raises(ReviewDenied):
        approvals.decide(proposal, "wrong", "approved")
    approvals.decide(proposal, reviewer, "approved")
    with pytest.raises(ReviewDenied):
        approvals.decide(proposal, reviewer, "approved")
    approvals.execute(proposal, reviewer)
    with pytest.raises(ReviewDenied):
        approvals.execute(proposal, reviewer)
    rows = approvals.list_for_reviewer(reviewer)
    assert rows[0]["status"] == "executed"
    with conversations.storage() as db:
        assert db.execute("SELECT count(*) FROM simulated_action_ledger").fetchone()[0] == 1
        assert [row[0] for row in db.execute("SELECT event FROM approval_events")] == [
            "proposed", "approved", "simulated_execution"]
    assert business.read_bytes() == before


def test_identity_scope_and_rejected_proposal(setup):
    _, conversations, approvals, reviewer, customer, code = setup
    with pytest.raises(SessionDenied):
        approvals.propose(SessionIdentity("C01"), code, request())
    with pytest.raises(SessionDenied):
        approvals.propose(customer, code, request(order="R-1002"))
    proposal = approvals.propose(customer, code, request())
    with pytest.raises(ReviewDenied):
        approvals.propose(customer, code, request("first", "R-1005", "refund_order"))
    approvals.decide(proposal, reviewer, "rejected")
    with pytest.raises(ReviewDenied):
        approvals.execute(proposal, reviewer)
    assert approvals.propose(customer, code, request("second")) != proposal


def test_policy_window_and_order_state_rechecked(setup):
    business, _, approvals, reviewer, customer, code = setup
    with pytest.raises(ReviewDenied):
        approvals.propose(customer, code, request("refund", "R-1005", "refund_order"))
    delivered = SessionIdentity("C01")
    delivered_code = approvals.conversations.start(delivered)
    if (date.today() - date(2026, 3, 1)).days > 30:
        with pytest.raises(ReviewDenied):
            approvals.propose(delivered, delivered_code, request("old", "R-1001", "refund_order"))
    proposal = approvals.propose(customer, code, request())
    approvals.decide(proposal, reviewer, "approved")
    with sqlite3.connect(business) as db:
        db.execute("UPDATE orders SET status='shipped' WHERE id='R-1005'")
    with pytest.raises(ReviewDenied):
        approvals.execute(proposal, reviewer)


def test_concurrent_execution_has_one_ledger_entry(setup):
    _, conversations, approvals, reviewer, customer, code = setup
    proposal = approvals.propose(customer, code, request())
    approvals.decide(proposal, reviewer, "approved")

    def attempt(_):
        try:
            approvals.execute(proposal, reviewer)
            return "executed"
        except ReviewDenied:
            return "denied"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == ["denied", "executed"]
    with conversations.storage() as db:
        assert db.execute("SELECT count(*) FROM simulated_action_ledger").fetchone()[0] == 1
