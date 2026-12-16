# ResolveAI v0.2 architecture

## Deterministic graph

```mermaid
flowchart LR
    START --> initialize --> authorize
    authorize -->|valid| classify
    authorize -->|invalid message| clarify
    authorize -->|identity or database failure| compose
    classify -->|supported| extract
    classify -->|unsupported| unsupported
    extract -->|valid request| lookup
    extract -->|missing, malformed or ambiguous| clarify
    lookup --> compose
    clarify --> compose
    unsupported --> compose
    compose --> audit --> END
```

`resolveai/agent/graph.py` compiles one LangGraph StateGraph with nine explicit nodes and three conditional edges. The longest path executes seven nodes. LangGraph also enforces a recursion limit of 16 for each turn. The application stores up to 1,001 incoming characters per turn and rejects messages beyond the 1,000-character limit. The typed state carries conversation, thread and turn IDs, validated customer ID, additive messages, intent, validated order IDs, tool data, validation codes, execution status, trace and final response. A pending intent can carry across clarification. An explicit reference like “it” can reuse the last successful order lookup within that conversation.

The application selects a synthetic customer independently of chat text. Authorization checks the customer's existence in SQLite. Tools bind customer and order IDs in SQL, and line-item reads repeat the ownership predicate. Foreign and nonexistent orders use the same result and response. Delivery reports seeded fulfillment status. Carrier tracking and estimated dates are unavailable in schema version 1. Item totals are integer paise and represent item value only.

## Persistence and observability

- `runtime/resolveai.sqlite3` is the existing, versioned business database. Its seed and schema are unchanged. The workflow opens it read-only.
- `runtime/workflow-v2/checkpoints.sqlite3` stores LangGraph checkpoints through `SqliteSaver` with synchronous durability. Each conversation has distinct server-generated thread and conversation IDs. Reset is required for a turn interrupted before END.
- `runtime/workflow-v2/sessions.sqlite3` stores the customer binding and SHA-256 digest of a random 256-bit resume code. The application verifies this binding before checkpoint reads, writes, reset or audit reads. Reset atomically replaces the binding and revokes the former code. Old checkpoint and audit rows remain on disk.
- A local file lock serializes workflow operations across threads and processes. This suits a single-machine demo. Checkpoint and audit commits span separate SQLite files, so a crash can leave an incomplete turn or a trace that includes an audit write but lacks the final checkpoint.
- The inspector displays the last turn and redacts order IDs, SKUs and product labels in tool data. Its separate final-response text is visible only within the active conversation. The audit node writes real events to a separate runtime table with status, intent, executed nodes, routes, validation codes, and timing through response composition. Audit rows omit chat text, order and customer identifiers, tool payloads, and resume codes. An audit write failure surfaces as a validation code in the inspector.
- The synthetic selector provides no production authentication. Resume-code protection applies at the application's service boundary. A local user with filesystem access can inspect the SQLite files. Use loopback and synthetic records.

The workflow uses no model or retrieval. Approval, refund, cancellation, sensitive action execution and production authentication remain outside this release.
