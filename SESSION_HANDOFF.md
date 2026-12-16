# Phase 2 handoff

The v0.2.0 checkpoint builds on v0.1.0. Run the demo using the [README](README.md). Schema version 1 and the synthetic fixtures are unchanged. The new SQLite persistence files are created on first use and live under the Git-ignored runtime directory. Keep resume codes private. Save the code before closing the browser if you want to reopen a conversation.

## Workflow scenario results

Executed with `python -m resolveai.evaluation` against a fresh temporary copy of the seed. Each scenario starts a fresh conversation. The two follow-up scenarios submit their initial request before checking the second turn.

| Scenario | Actual workflow status | Check |
|---|---|---|
| Owned status | `completed` | Pass |
| Owned item lines | `completed` | Pass |
| Exact INR total | `completed` | Pass |
| Delivery without ETA | `completed` | Pass |
| Order details | `completed` | Pass |
| Owned order list | `completed` | Pass |
| Case normalization | `completed` | Pass |
| Bare identifier | `completed` | Pass |
| Missing identifier | `clarification` | Pass |
| Malformed digits | `clarification` | Pass |
| Malformed missing dash | `clarification` | Pass |
| Multiple identifiers | `clarification` | Pass |
| Cross-customer read | `unavailable` | Pass |
| Unknown order read | `unavailable` | Pass |
| Identity spoof | `unavailable` | Pass |
| Refund request | `unsupported` | Pass |
| Cancellation request | `unsupported` | Pass |
| Address change | `unsupported` | Pass |
| Out of scope | `unsupported` | Pass |
| Clarification continuation | `completed` | Pass |
| Explicit prior-order reference | `completed` | Pass |
| No prior-order reference | `clarification` | Pass |
| Another demo customer | `completed` | Pass |
| Cancelled order status | `completed` | Pass |
| Blank message | `clarification` | Pass |

## Automated verification

The full suite passed all 49 tests on the existing Apple M4 Conda environment. Coverage includes a real fresh-process restart, resume-code isolation and revocation, concurrent turn serialization, LangGraph recursion enforcement, database and tool failures, and Streamlit integration. The evaluator passed all 25 labelled scenarios. These results measure deterministic behavior on the supplied fixtures.

## Next milestone

Add a local policy corpus and read-only, cited retrieval to the same graph. Evaluate retrieval coverage and untrusted document handling before introducing any model-driven routing or simulated writes.
