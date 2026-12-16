import sqlite3

import streamlit as st

from resolveai.db.store import inventory
from resolveai.orders.queries import items, list_orders

SECTIONS = {
    "Overview": "",
    "Customer Support Chat": "Customer conversations and response drafting",
    "Agent Workflow Inspector": "State transitions for a single LangGraph agent",
    "Knowledge Base": "Policy ingestion and retrieval",
    "Order Management": "",
    "Support Tickets": "Ticket inspection and triage",
    "Human Approval Center": "Review and validation of proposed actions",
    "Agent Evaluation Lab": "Evaluation cases and measured results",
    "Audit Logs": "Inspection of recorded business events",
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
    orders = list_orders()
    for status in sorted({order["status"] for order in orders}):
        count = sum(order["status"] == status for order in orders)
        st.progress(count / len(orders), text=f"{status.title()} · {count}")
    st.info("Open Order Management to inspect an order. The agent and business actions are disabled.")


def inspect_orders():
    orders = list_orders()
    status = st.selectbox("Status", ["All"] + sorted({o["status"] for o in orders}))
    visible = [o for o in orders if status in ("All", o["status"])]
    if not visible:
        st.warning("No orders available.")
        return
    st.dataframe([{"Order": o["id"], "Date": o["placed_on"], "Customer": o["name"],
                   "Status": o["status"], "Item value": money(o["total_paise"])}
                  for o in visible], hide_index=True, width="stretch")
    selected = st.selectbox("Inspect order", [o["id"] for o in visible])
    order = next(o for o in visible if o["id"] == selected)
    st.subheader(f"{selected} · {order['status'].title()}")
    st.text(f"{order['name']}  ·  {order['placed_on']}")
    st.dataframe([{"SKU": i["sku"], "Product": i["product"], "Qty": i["quantity"],
                   "Unit price": money(i["unit_paise"]),
                   "Line total": money(i["unit_paise"] * i["quantity"])}
                  for i in items(selected)], hide_index=True, width="stretch")
    st.metric("Item value · INR", money(order["total_paise"]))
    st.caption("Item values exclude delivery and do not indicate payment or refund.")


def help_center():
    st.subheader("Explore the demo")
    st.write("Use Overview for live counts. In Order Management, filter by status and select "
             "R-1005 to check two products and their line totals.")
    st.subheader("Local setup")
    st.write("Run from the project root. Initialization preserves an existing valid database.")
    st.code("conda activate resolveai\npython -m resolveai.db\npython -m streamlit run resolveai/frontend/app.py")
    st.write("The UI reads SQLite directly. To check the separate API, start it in another activated terminal.")
    st.code("python -m uvicorn resolveai.api.main:app --host 127.0.0.1 --port 8000")
    st.write("Open http://127.0.0.1:8000/health for liveness and /ready for database checks. "
             "If initialization fails on an existing file, preserve it and check the schema version.")
    st.warning("Use synthetic records only. No chat, model, approvals or payments are active.")


st.set_page_config(page_title="ResolveAI · Local demo", layout="wide")
st.sidebar.title("ResolveAI")
st.sidebar.caption("V0.1.0  /  LOCAL DEMO")
section = st.sidebar.radio("Workspace", list(SECTIONS),
                           format_func=lambda s: f"{s} · Planned" if SECTIONS[s] else s)
st.caption("SYNTHETIC DATA   /   READ ONLY")
st.title(section)
if SECTIONS[section]:
    st.info(f"Planned · {SECTIONS[section]} is outside this release.")
elif section == "Help Center":
    help_center()
else:
    try:
        overview() if section == "Overview" else inspect_orders()
    except (sqlite3.Error, ValueError, OSError):
        st.error("Database unavailable. See Help Center for initialization and readiness checks.")
