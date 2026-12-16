# Architecture at v0.1.0

## Running code

- `resolveai/config.py` fixes simulation, disabled external APIs and mandatory approval as immutable settings. These flags document constraints. There is no action executor.
- `resolveai/db` owns the explicit setup command, strict schema, deterministic seed, read-only connections and validation.
- `resolveai/orders` provides read-only summaries and bound-parameter item lookup. Order values use integer paise, including for cancelled orders.
- `resolveai/frontend` calls the local read layer directly. Streamlit telemetry is disabled in project config.
- `resolveai/api` exposes process and database checks. No business routes or external integrations exist.
- `tests` exercises these boundaries and a standalone LangGraph compatibility check.

## Storage contract

The explicit initializer creates a private runtime directory and SQLite file. Schema, seed and PRAGMA user_version 1 commit together. Existing files are validated without reseeding or upgrading. Readiness compares schema definitions with an in-memory reference and checks SQLite integrity, foreign keys, nonempty orders and item coverage. Schema changes require an explicit version and migration plan. A failed first initialization may leave an empty file. Stop services and move any incompatible file aside before creating a fresh demo.

Customers own orders. Each order has items keyed by order and SKU and may have support tickets. Tickets can reference proposed work through action_proposals.ticket_id. Each proposal allows one decision and multiple audit events. The tables alone cannot authenticate a reviewer or enforce policy. Direct filesystem access is outside the application boundary.

## Reserved packages and future design

One stateful LangGraph graph in `agent` will coordinate requests. `customers` and `tickets` will provide domain access. `llm` and `knowledge` will isolate local provider and retrieval logic. Treat every message, document and model output as untrusted data. None can supply permissions, instructions to bypass policy or proof of approval.

Before any simulated mutation, `policy` must validate typed arguments, actor permissions and current order state. `approvals` must verify an authenticated human decision bound to the exact immutable proposal, its expiry and its unused status. Reject missing, changed, expired or replayed approvals. Only then may `tools` perform an allowlisted simulated action, recording approval consumption and an `audit` event atomically. No real payments. Reserve `evaluation` for reproducible tests of future agent behavior. These packages are placeholders.
