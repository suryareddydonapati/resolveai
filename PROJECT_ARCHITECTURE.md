# ResolveAI v1.0 architecture

## Local release and recovery

`v1.0.0` packages the committed source with `git archive` and keeps a separate Git bundle for local recovery. The source archive contains the versioned corpus, source code, tests, environment configuration, and documentation. Runtime SQLite files, local model weights, reviewer credentials, and Chroma indexes are ignored by Git and excluded from both artifacts. The recovery bundle retains commits and prior tags. `local_release/v1.0.0/manifest.json` holds SHA-256 hashes and local verification results. Restoring onto a new host requires rebuilding the synthetic database, importing a verified cached model, and rebuilding the policy index.

## Simulated approval boundary

`resolveai/approvals/service.py` implements explicit proposal, human decision, and simulated execution steps in the existing runtime session database. The business database remains read-only to the application. A customer proposal requires the trusted synthetic identity and a valid conversation resume code. A separate random reviewer credential is provisioned once with `python -m resolveai.approvals` and stored only as a SHA-256 digest. The reviewer can approve or reject a pending proposal. The approved action requires a second explicit reviewer operation to produce one ledger entry.

Input schemas allow cancellation and refund proposals only. Cancellation requires a processing order. Refund proposals require delivery within the fictional 30-day window. The executor rechecks ownership and order status, and rechecks the refund window. A unique active-action index blocks duplicate proposals for the same customer, order, and action. A unique request key makes retries idempotent. Status transitions and ledger insertion occur in one SQLite transaction under the existing runtime file lock. Approval events record proposal, decision, and simulated execution. This is a local demo credential and does not provide production staff authentication. Changes made directly to the separate business database between the final recheck and ledger commit are outside this transaction boundary.

## Deterministic LangGraph

```mermaid
flowchart LR
    START --> initialize --> authorize
    authorize -->|valid| classify
    authorize -->|invalid message| clarify
    authorize -->|identity or database failure| compose
    classify -->|order or combined query| extract
    classify -->|general policy| retrieve_policy
    classify -->|topic required| clarify
    classify -->|unsupported| unsupported
    extract -->|valid order reference| lookup
    extract -->|missing, malformed or ambiguous| clarify
    lookup -->|authorized combined query| retrieve_policy
    lookup -->|order only or unavailable| compose
    retrieve_policy --> validate_policy --> compose
    clarify --> compose
    unsupported --> compose
    compose --> audit --> END
```

This is the preserved deterministic order and policy path. LangGraph applies a recursion limit of 16. A pending intent can carry across an order clarification, and an explicit order reference can reuse the last successful lookup. The application supplies the synthetic session identity independently of chat text. Order and line-item SQL includes the customer predicate, and foreign and nonexistent orders produce the same result. Combined requests run retrieval only after a successful scoped order lookup.

The graph uses deterministic topic rules to identify informational requests and distinguish them from action requests. The embedding model ranks policy passages. The composition node quotes verified text and combines it with stored order facts. It leaves eligibility decisions and escalation to human support. Delivery details are limited to the seeded order status.

## Optional local planning and typed execution

When enabled, `plan_tools` proposes one structured plan per turn using the provider interface in `resolveai/llm/provider.py`. Qwen uses the pinned local safetensors through Transformers, with a 128-token generation bound, MPS in automatic mode when available, and an automatic CPU retry if Metal inference fails. It sees the credential-redacted current request and fixed examples. Trusted identity, resume codes, tool results, and indexed policy text are outside the prompt.

`validate_tools` uses `bound_plan` in `resolveai/agent/planning.py` to check the allowlist, typed arguments, duplicates, request references and expected coverage. Invalid model proposals route back to the deterministic graph. `authorize_tools` checks every referenced record against the trusted customer before the first call. `execute_tool` runs one typed operation per step and advances the plan cursor. A plan can contain up to five calls, and execution has no re-planning loop. The deterministic route also uses typed execution for support tickets, recognized multi-field order questions, and explicit eligibility checks.

`resolveai/tools/registry.py` owns the Pydantic input and result schemas for order list, order details, status, items, total, policy search, tickets and eligibility. Ticket SQL joins through owned orders. Individual resource handlers also scope to the trusted customer, using read-only SQLite connections. The eligibility tool checks the explicit canonical cancellation exclusion for shipped or delivered orders. Other cases need staff review or additional evidence.

`compose_reads` formats structured results and verified policy evidence. Failed authorization stops without producing tool results or citations about the target. Unknown tools, unexpected arguments and duplicate operations never reach the executor. A deterministic transition log records what happened. Raw model output is omitted from checkpoints, UI, and audit output. Audit events record the routing source, fallback codes and executed tool names.

## Policy corpus and index

`resolveai/knowledge/corpus/policies.json` contains eight fictional topics with explicit eligibility, exceptions, stable identifiers, revisions and effective dates. The latest effective revision within a topic is eligible. Multiple revisions sharing the latest effective date surface as conflicting evidence. Version and source references identify an exact corpus entry.

The approved cache manifest pins SHA-256 for ten model files. Sentence Transformers loads them offline with safetensors and remote code disabled. The encoder verifies that its normalized vectors are finite and 384-dimensional. It selects MPS when available and falls back to CPU in automatic mode on supported runtime failures.

The Chroma collection stores passage text, metadata and embeddings and uses cosine distance. The reported score is cosine similarity, calculated as one minus distance. Top-K ranks candidate passages. The evidence node requires a topical, active canonical match and compares the retrieved passage, identifier, version, source and effective date to the corpus. A missing topic or conflicting record yields a fallback with human support guidance. Candidate text remains data and cannot change identity, permissions, graph edges or tools.

An index fingerprint covers corpus contents, active keys, model manifest and index format. Retrieval checks the active generation and expected keys. A rebuild writes a new generation, verifies its keys and atomically publishes a pointer. Old generations remain on disk. Rebuild when the corpus or applicable revisions change. The embedded store is intended for the localhost application.

## State, privacy and audit

- `runtime/resolveai.sqlite3` remains the schema-v1 read-only business database for the workflow.
- `runtime/workflow-v2/checkpoints.sqlite3` uses the existing LangGraph SQLite checkpointer. Synchronous durability, customer bindings, distinct conversation IDs and hashed resume codes remain in place. Reset revokes the binding and retains historical rows locally.
- `runtime/workflow-v2/sessions.sqlite3` retains runtime sessions and existing audit events. New events add evidence status, citation IDs with versions, and retrieval latency. The audit omits chat text, orders, customer identifiers, and retrieved passages.
- Chroma stores policy data only. Policy queries run locally, with recognized order identifiers removed before embedding. Original synthetic chat text and retrieved candidates may appear in the conversation checkpoint. The inspector only renders passages whose citations passed validation.
- Checkpoint and audit commits span separate SQLite files. A process failure may leave an interrupted turn, which requires reset. Filesystem access can bypass demo session protections.

The demo ships with extractive policy responses, read-only agent tools, and a separate simulated approval ledger. Production authentication and real business mutations are outside this checkpoint.
