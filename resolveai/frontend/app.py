import sqlite3

import streamlit as st

from resolveai.agent.session import Conversations
from resolveai.db.store import inventory, reader
from resolveai.frontend.knowledge import policy_page
from resolveai.frontend.approvals import approval_page
from resolveai.frontend.workflow import choose_identity, render
from resolveai.tools.order_read import owned_order, owned_orders

SECTIONS = {
    "Overview": "",
    "Customer Support Chat": "",
    "Agent Workflow Inspector": "",
    "Knowledge Base": "",
    "Order Management": "",
    "Support Tickets": "Ticket inspection and triage",
    "Human Approval Center": "",
    "Agent Evaluation Lab": "Evaluation cases and measured results",
    "Audit Logs": "",
    "Help Center": "",
}


def money(paise):
    return f"₹{paise // 100:,}.{paise % 100:02d}"


def overview():
    counts = inventory()
    st.subheader("Store snapshot")
    for col, key in zip(st.columns(4), list(counts)[:4]):
        col.metric(key.replace("_", " ").title(), counts[key], border=True)
    st.subheader("Orders by status")
    with reader() as db:
        counts_by_status = db.execute("SELECT status, COUNT(*) FROM orders GROUP BY status").fetchall()
    for status, count in counts_by_status:
        st.progress(count / counts["orders"], text=f"{status.title()} · {count}")
    st.info("Use Customer Support Chat for the deterministic workflow or inspect your demo orders directly.")


def inspect_orders(actor, database):
    orders = owned_orders(actor.customer_id, database)
    status = st.selectbox("Status", ["All"] + sorted({o["status"] for o in orders}), key="order_status_filter")
    visible = [o for o in orders if status in ("All", o["status"])]
    if not visible:
        st.warning("No orders available.")
        return
    st.dataframe([{"Order": o["id"], "Date": o["placed_on"], "Status": o["status"], "Item value": money(o["total_paise"])}
                  for o in visible], hide_index=True, width="stretch")
    selected = st.selectbox("Inspect order", [o["id"] for o in visible], key="inspect_order")
    order = owned_order(actor.customer_id, selected, database)
    if order is None:
        st.warning("That order is no longer available.")
        return
    st.subheader(f"{selected} · {order['status'].title()}")
    st.text(order["placed_on"])
    st.dataframe([{"SKU": i["sku"], "Product": i["product"], "Qty": i["quantity"],
                   "Unit price": money(i["unit_paise"]),
                   "Line total": money(i["unit_paise"] * i["quantity"])}
                  for i in order["items"]], hide_index=True, width="stretch")
    st.metric("Item value · INR", money(order["total_paise"]))
    st.caption("Item values exclude delivery and do not indicate payment or refund.")


def help_center():
    st.subheader("Explore the demo")
    st.write("Choose Dev Rao in Customer Support Chat, start a conversation, and ask "
             "“Can I cancel R-1005?” The answer shows the synthetic policy citation. "
             "Request human review beside the answer, then use Human Approval Center "
             "for a separate reviewer decision and simulated execution.")
    st.write("Order Management shows the source order and item values. Audit Logs and "
             "Agent Workflow Inspector show the conversation's recorded work.")
    st.subheader("Local setup")
    st.write("Run from the project root. Initialization preserves an existing valid database.")
    st.code("conda activate resolveai\npython -m resolveai.db\npython -m streamlit run resolveai/frontend/app.py")
    st.write("The UI reads SQLite directly. To check the separate API, start it in another activated terminal.")
    st.code("python -m uvicorn resolveai.api.main:app --host 127.0.0.1 --port 8000")
    st.write("Open http://127.0.0.1:8000/health for liveness and /ready for database checks. "
             "If initialization fails on an existing file, preserve it and check the schema version.")
    st.write("Start a conversation with a demo customer. Save the private resume code to reopen "
             "it after restart. The workflow uses deterministic rules and reads synthetic orders.")


st.set_page_config(page_title="ResolveAI · Local demo", layout="wide")
st.sidebar.title("ResolveAI")
st.sidebar.caption("V1.0.0  /  LOCAL DEMO")
section = st.sidebar.radio("Workspace", list(SECTIONS),
                           format_func=lambda s: f"{s} · Planned" if SECTIONS[s] else s, key="workspace_section")
st.caption("SYNTHETIC DATA   /   SIMULATED ACTIONS")
st.title(section)
if SECTIONS[section]:
    st.info(f"Planned · {SECTIONS[section]} is outside this release.")
elif section == "Help Center":
    help_center()
else:
    try:
        if section == "Knowledge Base":
            policy_page()
        elif section == "Human Approval Center":
            approval_page()
        elif section == "Overview":
            overview()
        else:
            service = Conversations()
            actor = choose_identity(service)
            if section == "Order Management":
                inspect_orders(actor, service.database)
            else:
                render(section, service, actor)
    except (sqlite3.Error, ValueError, OSError):
        st.error("Database unavailable. See Help Center for initialization and readiness checks.")
