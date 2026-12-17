import streamlit as st
from uuid import uuid4

from resolveai.agent.graph import MAX_MESSAGE
from resolveai.agent.session import Conversations, InterruptedTurn, SessionDenied
from resolveai.agent.state import SessionIdentity
from resolveai.approvals.service import ActionRequest, Approvals, ReviewDenied
from resolveai.customers.identity import demo_customers
from resolveai.frontend.knowledge import show_evidence
from resolveai.llm.qwen import DEFAULT_PATH, local_planner


def choose_identity(service: Conversations):
    customers = demo_customers(service.database)
    st.sidebar.caption("Synthetic identity selector for demonstration only. It does not authenticate users.")
    if not customers:
        st.info("No synthetic customers are available.")
        st.stop()
    previous = st.session_state.get("active_demo_customer")
    selected = st.sidebar.selectbox(
        "Demo customer", list(customers), format_func=customers.__getitem__, key="demo_customer_picker",
        index=list(customers).index(previous) if previous in customers else 0,
    )
    st.session_state["active_demo_customer"] = selected
    return SessionIdentity(selected)


def render(section, service, actor):
    if section == "Customer Support Chat":
        experimental = st.sidebar.toggle("Experimental local Qwen planner", key="use_local_qwen")
        if experimental:
            service.planner = local_planner()
            status = "Local model files found" if DEFAULT_PATH.is_dir() else "Local model files missing"
            st.sidebar.caption(f"{status}. Read-only plans are validated before execution.")
        else:
            st.sidebar.caption("Deterministic routing")
    codes = st.session_state.setdefault("conversation_codes", {})
    code = codes.get(actor.customer_id)
    with st.sidebar.expander("Conversation", expanded=not code):
        with st.form("resume", clear_on_submit=True):
            supplied = st.text_input("Private resume code", type="password", max_chars=43)
            if st.form_submit_button("Resume conversation"):
                try:
                    service.validate(actor, supplied.strip())
                except SessionDenied:
                    st.error("Conversation unavailable for this demo customer.")
                else:
                    codes[actor.customer_id] = supplied.strip()
                    st.rerun()
        if not code and st.button("Start conversation"):
            codes[actor.customer_id] = service.start(actor)
            st.rerun()
        if code:
            with st.popover("Show private resume code"):
                st.caption("Save this code to resume after a browser or server restart. Keep it private.")
                st.code(code)
            if st.button("Reset conversation"):
                try:
                    codes[actor.customer_id] = service.reset(actor, code)
                except SessionDenied:
                    codes.pop(actor.customer_id, None)
                st.rerun()
    if not code:
        st.info("Start or resume a conversation from the sidebar.")
        return

    try:
        state, pending = service.snapshot(actor, code)
        if section == "Customer Support Chat":
            chat(service, actor, code, state, pending)
        elif section == "Agent Workflow Inspector":
            inspector(state, pending)
        else:
            events = service.events(actor, code)
            if not events:
                st.info("No workflow events have been recorded for this conversation.")
            for event in events:
                with st.expander(f"{event['recorded_at']} UTC · {event['intent']} · {event['status']}"):
                    st.json(event)
    except SessionDenied:
        codes.pop(actor.customer_id, None)
        st.warning("Conversation unavailable. Start a new conversation from the sidebar.")


def chat(service, actor, code, state, pending):
    st.caption("Ask about an order or a synthetic policy. Review requests need a separate human decision.")
    for message in state.get("messages", []):
        with st.chat_message(message["role"]):
            st.text(message["content"])
    show_evidence(state)
    review_requests(service, actor, code, state)
    if state.get("executed_nodes"):
        with st.expander("Latest workflow path"):
            show_path(state)
            show_planning(state)
    if pending:
        st.warning("The previous turn was interrupted. Reset the conversation to continue.")
        return
    if message := st.chat_input("Ask about your synthetic orders", max_chars=MAX_MESSAGE):
        try:
            with st.status("Running order workflow…") as progress:
                service.submit(actor, code, message, on_stage=lambda node: progress.update(
                    label=f"Workflow · {node.replace('_', ' ')}"
                ))
        except InterruptedTurn:
            st.warning("The previous turn was interrupted. Reset the conversation to continue.")
        except SessionDenied:
            st.session_state.get("conversation_codes", {}).pop(actor.customer_id, None)
            st.warning("This conversation is unavailable. Start or resume a conversation from the sidebar.")
        except (ValueError, OSError):
            st.error("The request could not be completed. Check the local database and try again.")
        else:
            st.rerun()


def review_requests(service, actor, code, state):
    approvals = Approvals(service)
    requests = approvals.list_for_customer(actor, code)
    if requests:
        with st.expander("My simulated review requests"):
            for request in requests:
                st.text(f"{request['order_id']} · {request['action'].replace('_', ' ')} · {request['status']}")

    if state.get("intent") != "order_policy" or state.get("status") != "completed":
        return
    if state.get("evidence_status") != "verified" or len(state.get("order_ids", [])) != 1:
        return
    topics = state.get("policy_topics", [])
    action = {"cancellations": "cancel_order", "returns": "refund_order"}.get(
        topics[0] if len(topics) == 1 else ""
    )
    if not action:
        return
    order_id = state["order_ids"][0]
    st.caption("A request sends this synthetic action for human review. It does not execute the action.")
    if st.button(f"Request review for {order_id}", key=f"request_{state['turn_id']}"):
        request_key = st.session_state.setdefault(f"review_key_{state['turn_id']}", uuid4().hex)
        try:
            proposal_id = approvals.propose(actor, code, ActionRequest(
                action=action, order_id=order_id, request_key=request_key
            ))
        except ReviewDenied as error:
            st.warning(str(error))
        except SessionDenied:
            st.warning("This conversation is unavailable. Start or resume a conversation from the sidebar.")
        else:
            st.session_state.pop(f"review_key_{state['turn_id']}", None)
            st.success(f"Review requested. Proposal {proposal_id}. Open Human Approval Center for the human decision.")


def redact(value):
    """Keep operational details while hiding IDs and catalogue labels in the trace."""
    if isinstance(value, dict):
        return {key: "[redacted]" if key in {"id", "order_id", "ticket_id", "sku", "product", "subject"} else redact(item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def inspector(state, pending):
    if not state:
        st.info("Submit an order request in Customer Support Chat to see its trace.")
        return
    cols = st.columns(3)
    cols[0].metric("Latest stage", state.get("stage", "queued"))
    cols[1].metric("Execution", "interrupted" if pending else state.get("status", "queued"))
    latency = state.get("latency_ms")
    cols[2].metric("Node latency", f"{latency:.3f} ms" if latency is not None else "Pending")
    show_path(state)
    show_planning(state)
    st.subheader("Tool input and output")
    st.json({"input": redact(state.get("tool_request", {})), "output": redact(state.get("tool_result", {}))})
    for error in state.get("errors", []):
        st.warning(error.replace("_", " "))
    show_evidence(state)
    st.subheader("Final response")
    st.text(state.get("final_response", ""))


def show_path(state):
    st.text(" → ".join(state.get("executed_nodes", [])))
    for edge in state.get("routes", []):
        st.text(f"{edge['from']} → {edge['to']}")


def show_planning(state):
    planner = state.get("planner")
    if not planner:
        return
    st.caption(f"Routing source {planner.get('source')} · Planner {planner.get('status')}")
    if planner.get("model"):
        st.text(f"{planner['model']} · {planner['device'].upper()} · {planner['latency_ms']:.1f} ms")
        if planner.get("input_tokens") is not None:
            st.text(f"Prompt tokens {planner['input_tokens']} · Generated tokens {planner['output_tokens']}")
    if state.get("fallback"):
        st.info(f"Deterministic fallback · {state['fallback'].replace('_', ' ')}")
    if state.get("proposed_tools") or state.get("validated_calls"):
        st.json({"selected": state.get("proposed_tools", []),
                 "validated": redact(state.get("validated_calls", [])),
                 "results": redact(state.get("tool_steps", []))})
