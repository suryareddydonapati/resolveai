# Phase 1 handoff

The local checkpoint is v0.1.0. Follow the [README](README.md) from the repository root. The initialized file at `runtime/resolveai.sqlite3` is ignored by Git and reproducible from SQL. It contains 4 customers, 6 orders, 9 line items, 3 tickets, 0 proposals, 0 decisions and 0 audit events. Dates and prices are fixed synthetic examples.

Verified on Apple M4 with arm64 Python 3.11.18 and SQLite 3.54.1. Dependency checks passed. All 17 tests passed, including Streamlit AppTest and a one-node LangGraph 1.3.3 state update from 1 to 2. Loopback checks returned HTTP 200 for both API endpoints, Streamlit health and the root page. Both servers were stopped.

No production agent, reviewer authentication, approval enforcement service, RAG, provider, audit writer or evaluation results exist. Configuration is fixed for this demo. Keep secrets, customer data and runtime files out of commits. Do not enable external tracing.

## Recommended next milestone

Build a single read-only stateful graph for synthetic order lookup. Start with deterministic inputs and explicit customer scope. Test unknown orders, cross-customer access, untrusted instructions and unsupported mutation requests before connecting a model. Keep all writes unavailable.
