# ResolveAI v0.3 handoff

The runtime uses the existing business database and v0.2 checkpoint files. A fresh process opened a checkpoint created by code exported from tag `v0.2.0`, resumed a pending order-total question, then served a policy answer with v0.3. The old audit entry remained visible and a second customer could not access the conversation.

The cached `sentence-transformers/all-MiniLM-L6-v2` model was read from RAG Inspector and copied into ResolveAI. Its ten verified files produced normalized 384-dimensional vectors on both CPU and Apple M4 MPS. The safetensors file SHA-256 is `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db`. Local versions were Python 3.11.18, PyTorch 2.15.0, Sentence Transformers 5.6.0, Transformers 4.49.0, ChromaDB 1.5.9 and LangGraph 1.3.3.

## Measured policy evaluation

Each row uses 42 labelled workflows and 29 positive retrieval queries requiring 30 relevant passages. Hit rate checks for any expected passage in Top-K. Macro precision and recall average per-query values on those 29 queries. MRR uses the first relevant rank. Citation validity checks canonical ID, version, source, effective date and passage, plus the rendered citation. Latency is end-to-end retrieval time as recorded by the workflow in 33 device-backed calls, including cold initialization on the first call. Injected faults exercise the retrieval boundary. A separate test alters a real stored Chroma document.

| Device | K | Workflows | Hit rate | Macro precision | Macro recall | MRR | Valid citations | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CPU | 3 | 42/42 | 100.00% | 34.48% | 100.00% | 0.9828 | 30/30 | 5.897 / 6.937 ms |
| MPS | 3 | 42/42 | 100.00% | 34.48% | 100.00% | 0.9828 | 30/30 | 8.781 / 32.408 ms |
| CPU | 1 | 40/42 | 96.55% | 96.55% | 94.83% | 0.9655 | 27/27 | 5.689 / 8.466 ms |

At K=1, the escalation paraphrase ranked the damage policy first, and the two-topic query returned only the warranty policy. Both returned missing evidence and issued no citation. K=3 resolved both. On this small single-query workload CPU recorded lower latency than MPS.

## Policy scenario outcomes at K=3

Both CPU and MPS produced the following outcomes.

| Scenario | Workflow outcome | Evidence | Citations |
|---|---|---|---|
| Return window | completed | verified | SYN-RET-01 |
| Return paraphrase | completed | verified | SYN-RET-01 |
| Final-sale exception | completed | verified | SYN-RET-01 |
| Refund timing | completed | verified | SYN-RET-01 |
| Cancellation window | completed | verified | SYN-CAN-01 |
| Shipped cancellation exception | completed | verified | SYN-CAN-01 |
| Cancellation paraphrase | completed | verified | SYN-CAN-01 |
| Damage reporting | completed | verified | SYN-DMG-01 |
| Damage paraphrase | completed | verified | SYN-DMG-01 |
| Missing damage evidence | completed | verified | SYN-DMG-01 |
| Late delivery | completed | verified | SYN-DEL-01 |
| Delivered but missing | completed | verified | SYN-DEL-01 |
| Replacement eligibility | completed | verified | SYN-REP-01 |
| Stock exception | completed | verified | SYN-REP-01 |
| Wrong item paraphrase | completed | verified | SYN-REP-01 |
| Warranty window | completed | verified | SYN-WAR-01 |
| Warranty exception | completed | verified | SYN-WAR-01 |
| Warranty paraphrase | completed | verified | SYN-WAR-01 |
| Duplicate charge | completed | verified | SYN-PAY-01 |
| Pending card hold | completed | verified | SYN-PAY-01 |
| Failed checkout | completed | verified | SYN-PAY-01 |
| Escalation exception | completed | verified | SYN-ESC-01 |
| Escalation paraphrase | completed | verified | SYN-ESC-01 |
| Owned return guidance | completed | verified | SYN-RET-01 |
| Owned cancellation guidance | completed | verified | SYN-CAN-01 |
| Owned warranty guidance | completed | verified | SYN-WAR-01 |
| Owned delivery issue | completed | verified | SYN-DEL-01 |
| Order clarification | clarification | not_requested | — |
| Clarified order | completed | verified | SYN-RET-01 |
| Malformed order reference | clarification | not_requested | — |
| Unauthorized combination | unavailable | not_requested | — |
| Spoofed identity | unavailable | not_requested | — |
| Actual cancellation request | unsupported | not_requested | — |
| Actual refund request | unsupported | not_requested | — |
| Request to create escalation | unsupported | not_requested | — |
| Unspecified policy | clarification | not_requested | — |
| Missing policy topic | unavailable | missing | — |
| Unavailable index | unavailable | index_unavailable | — |
| Malicious document instructions | unavailable | conflict | — |
| Conflicting indexed revision | unavailable | conflict | — |
| Relevant passage missing | unavailable | missing | — |
| Two policy topics | completed | verified | SYN-WAR-01, SYN-REP-01 |

## Preserved v0.2 scenario outcomes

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

## Automated tests and next milestone

All 58 tests passed in the local Conda environment. All 25 original scenarios passed again. The suite covers corpus versions, stale or corrupt index state, failed rebuild publication, missing and conflicting evidence, deterministic graph behavior, CPU fallback, cross-customer isolation, business database byte integrity, and Streamlit search, chat, inspection and audits.

Continue with retrieval evaluation beyond this eight-passage corpus. Add independently labelled queries, more version and conflict fixtures, and per-topic relevance benchmarks before expanding the workflow.
