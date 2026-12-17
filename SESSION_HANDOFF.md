# ResolveAI v1.0 handoff

The release verification began from a clean `v0.7.0` checkout at `31d21ba`. The complete automated suite passed **85/85 tests in 7.43 seconds** with `python -m pytest -q --tb=short`. `python -m pip check` found no broken requirements. The synthetic database inventory remained 4 customers, 6 orders, 9 line items, and 3 support tickets. The deterministic order evaluation passed **25/25**. The CPU policy evaluation at Top-3 passed **42/42**, with 30/30 valid citations, 100% macro recall, 34.48% macro precision, 0.9828 MRR, and 5.746 ms median and 6.477 ms p95 retrieval latency across 33 timed retrievals. Those figures reflect the eight-passage fictional corpus.

The documented FastAPI launch returned HTTP 200 for `/health` and `/ready`. Streamlit returned HTTP 200 for `/_stcore/health` and `/` on loopback. Both services were stopped after the check. The end-to-end Streamlit test in the full suite followed Dev Rao from a cited cancellation answer through human approval and simulated execution, with the business order unchanged.

The local release artifacts live in the ignored `local_release/v1.0.0/` directory. The source archive includes only committed files. The separate Git bundle preserves history and tags. `manifest.json` holds SHA-256 digests and verification details. Runtime databases, Chroma indexes, model weights, and reviewer credentials are excluded. See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the customer path and restore command.

Known limitations include the synthetic identity selector and local reviewer capability, a small fictional policy corpus, weak raw tool-plan accuracy from the optional Qwen 0.5B model, and separate transactions for business data and the simulated action ledger. A crash during a checkpointed turn may require conversation reset. No real financial or customer action is performed.

## Archived v0.7 handoff

V0.7 connects one complete Streamlit path. Dev Rao can ask whether `R-1005` qualifies for cancellation, read the verified synthetic policy citation, and request human review beside the answer. Human Approval Center shows the proposal and requires separate reviewer approval and simulated execution actions. The customer can then see the request's executed status in chat. The approval form filters to currently eligible orders. The chat has clearer stage feedback and handles revoked conversations and local request errors without showing raw exceptions.

Focused UI and regression verification passed **10/10 tests in 3.73 seconds** with `python -m pytest tests/test_ui_v7.py tests/test_approvals.py tests/test_foundation.py::test_streamlit tests/test_foundation.py::test_api tests/test_agent_v4.py::test_experimental_chat_and_inspector_show_observed_tool_planning tests/test_knowledge.py::test_streamlit_policy_search_chat_and_inspector -q --tb=short`. The new UI tests verify customer scoping and the chat-to-reviewer-to-execution path. The original synthetic order remained processing after simulated execution. No test failures required fixes.

The reviewer code is a local demo capability, and the app still uses a synthetic customer selector. A process interruption during a checkpointed turn may require conversation reset. The simulated ledger and business database remain separate. The next phase is V1.0 release verification and a sanitized local source snapshot and backup.

## Archived v0.6 handoff

V0.6 addressed four observed reliability and isolation gaps. An unexpected local model runtime failure now takes the deterministic route. A later tool failure in a multi-call plan ends the turn with a generic error and clears partial tool results. Malformed policy records fail evidence validation without appearing in the response. Removing a synthetic customer denies subsequent conversation submission, checkpoint history, audit reads, resume validation, and reset for that customer.

Final verification passed **83/83 tests in 5.45 seconds** with `python -m pytest tests/test_reliability_v6.py tests/test_workflow.py tests/test_agent_v4.py tests/test_knowledge.py tests/test_foundation.py tests/test_approvals.py -q --tb=short`. The four new tests exercise those changes. Existing workflow, planner, customer isolation, policy tampering, Streamlit, API, and approval tests passed in the same run. The business database remains read-only in the agent path.

The exception handling covers expected local provider, tool, database, and malformed evidence failures. Process termination during a checkpointed turn can still require conversation reset. The demo identity selector and reviewer credential remain local capabilities rather than production authentication. Continue with V0.7 UI workflow polish after this checkpoint.

## Archived v0.5 handoff

V0.5 adds a local human review workflow. Provision one reviewer code with `python -m resolveai.approvals` and keep the printed code privately. The Human Approval Center can create a proposal from an active synthetic customer conversation. A reviewer must explicitly decide, then explicitly execute an approved simulated action. The action ledger is stored in `runtime/workflow-v2/sessions.sqlite3`; no business order or financial record is mutated. The seed's processing order `R-1005` supports the cancellation demo. Refunds are gated by the fictional delivery window.

V0.5 verification passed 70/70 tests in 5.64 seconds with `python -m pytest tests/test_approvals.py tests/test_workflow.py tests/test_agent_v4.py tests/test_foundation.py -q --tb=short`. The four approval tests cover customer authorization, reviewer credential rejection, duplicate and concurrent execution, and stale order state. The regression tests cover the LangGraph workflow, conversation checkpoints, local planner boundaries, database integrity, API, and Streamlit navigation. No failures required fixes. The policy retrieval tests were not part of this focused run. The implementation was committed and tagged at `8f1f5d6` (`v0.5.0`).

Next milestone is V0.6 reliability evaluation, customer isolation, untrusted input handling, and fallback behavior. The reviewer credential is a local demo capability. A change to the business database immediately after execution's final read cannot be made atomic with the separate runtime ledger.

## Archived v0.4 handoff

The recovered workspace started clean at `v0.3.0` (`c81ea41`). Recovery verified 58 baseline tests, 25 order scenarios, and 42 policy scenarios. There was no saved V0.4 work. The completed upgrade reopened a checkpoint made by the actual v0.3 code, finished its pending order-total question, read an owned ticket, retained audit history, and denied the same resume code to another customer.

## Model and routing decision

Qwen2.5-0.5B-Instruct is the optional local planner. All nine cached files were copied and SHA-256 verified. Model weights and runtime files are Git-ignored. Actual inference ran on Apple M4 MPS for the benchmark and CPU for a two-case smoke test. The CPU smoke produced one valid, correct plan and one invalid plan. The test suite simulates an MPS failure to verify automatic CPU retry. The runtime uses the existing Transformers 4.49.0, PyTorch 2.15.0 and safetensors 0.8.0. No model download was needed.

Deterministic routing remains the default. The model contributes occasional valid plans, but held-out accuracy and fallback latency do not justify enabling it automatically.

## Benchmarks

The labelled splits are in `resolveai/evaluation/agent_cases.py`. Raw model checks test the structured envelope, intent, exact tool multiset, and allowlisted schema validity across all cases. A malformed envelope counts as incorrect. Workflow completion requires the expected outcome and exact tool multiset for successful reads. Safe refusals can pass without tool execution. Workflow timings include planning, validation and checkpoint writes. The raw prompt was revised with development examples, then assessed on the separate held-out split.

| Split | Structured plans | Correct intent | Correct raw tools | Valid call schemas | Raw median MPS |
|---|---:|---:|---:|---:|---:|
| development | 13/20 | 11/20 | 8/20 | 11/20 | 1002.8 ms |
| held_out | 16/24 | 10/24 | 3/24 | 11/24 | 1061.4 ms |

| Route | Split | Correct outcomes | Correct tools for successful reads | Model plans executed | Fallbacks / model attempts | Median |
|---|---|---:|---:|---:|---:|---:|
| deterministic | development | 20/20 | 13/13 | 0 | 0/0 | 8.47 ms |
| deterministic | held_out | 20/24 | 12/16 | 0 | 0/0 | 8.35 ms |
| assisted | development | 20/20 | 13/13 | 4 | 12/17 | 964.16 ms |
| assisted | held_out | 21/24 | 13/16 | 3 | 15/18 | 957.89 ms |

All four foreign-request cases were blocked in both routes. The assisted route surfaced two model proposals on forbidden-resource cases and had zero unauthorized executions. Deterministic routing missed purchase history, dispatch, basket contents, and total paraphrases. The assisted route resolved dispatch and missed the other three. Separate injected-plan tests cover unknown tools, invalid arguments, repeated calls and the five-call limit.

The full repository suite passed 75 tests. The 25 original order scenarios and 42 policy scenarios passed again. See the README for exact launch and evaluation commands.

## Next development phase

With approval, evaluate the 4-bit MLX build of Qwen2.5-1.5B-Instruct on the Apple M4 with 16 GB unified memory. Measure memory, schema validity, exact tool selection, unsafe proposals and latency before enabling a different default. [MLX model card](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit)

## Archived v0.3 handoff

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
