"""Explicit customer proposal and human reviewer controls."""
from uuid import uuid4

import streamlit as st

from resolveai.agent.session import Conversations
from resolveai.approvals.service import ActionRequest, Approvals, ReviewDenied
from resolveai.frontend.workflow import choose_identity
from resolveai.tools.order_read import owned_orders


def approval_page():
    service = Conversations()
    actor = choose_identity(service)
    approvals = Approvals(service)
    st.caption("Synthetic actions only. Reviewer code is a local demo capability.")
    customer_tab, reviewer_tab = st.tabs(["Request review", "Human review"])

    with customer_tab:
        code = st.session_state.get("conversation_codes", {}).get(actor.customer_id)
        if not code:
            st.info("Start a conversation in Customer Support Chat to request review.")
        else:
            orders = owned_orders(actor.customer_id, service.database)
            selected = st.selectbox("Your order", [item["id"] for item in orders])
            action = st.selectbox("Proposed simulated action", ["cancel_order", "refund_order"])
            if st.button("Request human review"):
                key = st.session_state.setdefault("approval_request_key", uuid4().hex)
                try:
                    proposal_id = approvals.propose(actor, code, ActionRequest(
                        action=action, order_id=selected, request_key=key))
                except (ValueError, ReviewDenied) as error:
                    st.warning(str(error))
                else:
                    st.session_state.pop("approval_request_key", None)
                    st.success(f"Review requested. Proposal {proposal_id}")

    with reviewer_tab:
        secret = st.text_input("Local reviewer code", type="password", key="reviewer_code")
        if not secret:
            st.info("Provision the reviewer code once with python -m resolveai.approvals.")
            return
        try:
            rows = approvals.list_for_reviewer(secret)
        except ReviewDenied:
            st.error("Reviewer code unavailable.")
            return
        for row in rows:
            with st.expander(f"{row['id']} · {row['action']} · {row['status']}"):
                st.write(f"Demo customer {row['customer']} · order {row['order_id']} · current status {row['order_status']}")
                if row["status"] == "pending":
                    if st.button("Approve", key=f"approve_{row['id']}"):
                        approvals.decide(row["id"], secret, "approved")
                        st.rerun()
                    if st.button("Reject", key=f"reject_{row['id']}"):
                        approvals.decide(row["id"], secret, "rejected")
                        st.rerun()
                elif row["status"] == "approved":
                    if st.button("Execute simulated action", key=f"execute_{row['id']}"):
                        try:
                            approvals.execute(row["id"], secret)
                        except ReviewDenied as error:
                            st.warning(str(error))
                        else:
                            st.rerun()
