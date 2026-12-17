# Changelog

## v1.0.0 · 2026-12-17

- Verified the complete test suite, labelled order and policy evaluations, dependency health, and local API and UI launch.
- Documented the full synthetic customer and reviewer demonstration.
- Added local sanitized source and Git recovery artifacts with integrity checks.

## v0.7.0 · 2026-12-17

- Connected a verified order and policy answer to a scoped simulated review request in chat.
- Displayed customer review status across the chat and approval center.
- Filtered the approval form to currently eligible synthetic orders and improved reviewer error feedback.
- Added Streamlit coverage of the customer, reviewer, execution, and status path.

## v0.6.0 · 2026-12-17

- Added deterministic fallback for unexpected local model failures.
- Ended failed multi-tool turns safely without retaining partial tool results.
- Rejected malformed retrieved policy records without citing their contents.
- Denied conversation submission, history, audit reads, validation, and reset after customer removal.

## v0.5.0 · 2026-12-17

- Added customer-scoped proposals for simulated cancellation and refund actions.
- Added explicit reviewer approval or rejection and a separate simulated execution step.
- Added duplicate-action prevention, retry keys, state rechecks, and an append-only local event history.
- Enabled Human Approval Center for the synthetic demonstration.

## v0.4.0 · 2026-12-17

- Added an experimental, offline Qwen tool planner with deterministic fallback.
- Added typed read-only order, policy, eligibility and customer-scoped ticket tools.
- Added a five-call execution limit, duplicate detection and independent authorization.
- Exposed observed model metadata, validated tool traces and fallback events in Streamlit.
- Benchmarked 44 development and held-out scenarios. Kept deterministic routing as the default.

## v0.3.0 · 2026-12-16

- Added an eight-topic versioned synthetic policy corpus.
- Added verified local MiniLM inference and persistent, rebuildable Chroma indexing.
- Extended the existing LangGraph workflow with retrieval, canonical evidence verification and extractive responses.
- Enabled Knowledge Base browse and search, policy traces and citations in Streamlit, and evidence metadata in audit events.
- Added 42 labelled policy and order-policy scenarios and verified v0.2 checkpoint recovery.

## v0.2.0 · 2026-12-16

- Added one deterministic LangGraph workflow for customer-scoped order reads.
- Added local SQLite checkpoints, private resume codes, and conversation reset.
- Enabled Streamlit chat, workflow inspection, and conversation audit events.
- Scoped direct order inspection to the selected demo customer.
- Added 25 labelled scenarios and automated verification for isolation, restart, bounded execution, and failure handling.

## v0.1.0 · 2026-12-16

- Added Python 3.11 environment, modular packages and local-only demo settings.
- Added versioned SQLite initialization, synthetic fixtures and validation.
- Added Streamlit overview, order inspection, help and seven planned pages.
- Added FastAPI health and readiness checks, automated tests and a model-free LangGraph smoke test.
