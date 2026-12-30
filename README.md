# ResolveAI v1.0.0

ResolveAI is a local synthetic e-commerce support demo. One LangGraph workflow reads customer-scoped orders and support tickets, retrieves cited fictional policies, and composes grounded responses. Deterministic routing is the default. Customer Support Chat has an experimental switch for cached Qwen tool planning.

## Simulated human approval

Create a local reviewer credential once and save the printed code privately.

```sh
conda activate resolveai
python -m resolveai.approvals
```

In Customer Support Chat, choose a synthetic customer and start a conversation. Open Human Approval Center and request review for an eligible order. Enter the reviewer code in the Human review tab. Approval and execution require separate button presses. The final step writes a simulated ledger entry in the local runtime database. For the seed data, Dev Rao's processing order `R-1005` can be used to demonstrate a cancellation proposal. Existing delivered orders fall outside the synthetic 30-day refund window as of December 2026.

For the full UI path, select Dev Rao, ask `Can I cancel R-1005?`, review the cited policy answer, and select **Request review for R-1005** beside it. Human Approval Center accepts the reviewer code for the decision and separate simulated execution. Return to chat to see the request status. The synthetic order remains in its original state.

## Launch

Clone the repository and create the Python 3.11 Conda environment from the pinned specification. Existing environments can use `conda env update -f environment.yml` instead.

```sh
git clone https://github.com/suryareddy2026/resolveai.git
cd resolveai
conda env create -f environment.yml
conda activate resolveai
```

The exact pins reflect the original local release environment. Availability on other platforms has not been independently verified. Model files are not included. Obtain a trusted copy matching the SHA-256 manifest before building the index.

The original development checkout had verified embedding files in `runtime/models/all-MiniLM-L6-v2`. A fresh public checkout does not include them. Before running the index build command below, import a matching cached copy from your own trusted model directory. The example below uses an adjacent RAG Inspector cache; substitute the actual path on your machine.

```sh
python -m resolveai.knowledge import-model --source "../RAG INSPECTOR/models/all-MiniLM-L6-v2"
python -m resolveai.knowledge verify-model --device cpu
python -m resolveai.knowledge verify-model --device mps
```

The MPS check is optional and only for supported Apple hardware. Then initialize and launch:

```sh
python -m resolveai.db
python -m resolveai.knowledge build
python -m streamlit run resolveai/frontend/app.py --server.port 8501
```

The import verifies all files before copying and checks the staged copy against the recorded hashes. Each inference process also verifies the model before its first load. The runtime loads only local safetensors and configuration. Use `--device cpu` to build on a host without Apple Metal, or rely on automatic CPU selection and fallback. If the corpus changes or the index is missing, run the build command again. An incomplete build leaves the previous generation in place. `RESOLVEAI_POLICY_TOP_K` controls chat retrieval depth from 1 to 8 and defaults to 3. Knowledge Base search has a separate slider.

Open [Streamlit on loopback](http://127.0.0.1:8501). In Customer Support Chat, choose Mira Sen and start a conversation. Try `Can I return R-1001?` and `Does warranty cover liquid damage?`. Open Knowledge Base to browse versioned policies or search passages, Agent Workflow Inspector for the node trace and evidence, and Audit Logs for the conversation's events. Policies are fictional and the demo identity selector provides no production authentication.

Use the sidebar’s private resume code to reopen a conversation with the same demo customer after a restart. Reset opens a fresh conversation and revokes its old code. Runtime files stay in the ignored runtime directory.

### Optional local planner

The original development checkout used a verified cached copy of Qwen2.5-0.5B-Instruct. To reuse the same cache on a fresh checkout, run the import command before enabling the sidebar switch.

```sh
python -m resolveai.llm --source "../RAG INSPECTOR/models/Qwen2.5-0.5B-Instruct"
```

Chat and the inspector display actual model, device, token counts, tool plans, validation results, and fallbacks when available. Try `Status and total for R-1004`, `Show ticket T03`, or `Does R-1004 qualify for cancellation?` as Mira Sen. The eligibility check quotes the governing rule and directs incomplete cases to staff. Business data is read-only.

The separate health API can run in another activated terminal.

```sh
python -m uvicorn resolveai.api.main:app --host 127.0.0.1 --port 8000
```

Use [health](http://127.0.0.1:8000/health) and [database readiness](http://127.0.0.1:8000/ready). Readiness checks the business database. Streamlit policy retrieval reports unavailable or stale indexes separately.

## Verify

```sh
python -m pip check
python -m pytest -q
python -m resolveai.evaluation
python -m resolveai.evaluation.policies --device cpu --top-k 3
python -m resolveai.evaluation.model_probe --device mps
python -m resolveai.evaluation.agent --device mps
```

The original December 2026 local release documented 85/85 passing automated tests, 25/25 order scenarios, 42/42 policy scenarios and 30/30 valid citations on an eight-passage fictional corpus. A separate Linux source review on December 30, 2026 reran 15 foundation tests (all passed), covering database behavior, settings and API endpoints, and compiled the Python source. The full LangGraph, model-backed and UI suites were not rerun in that review because the original dependencies and model artifacts were unavailable. These are synthetic demo results, not production performance or evidence of deployment.

See the [architecture](PROJECT_ARCHITECTURE.md), [scenario results and handoff](SESSION_HANDOFF.md), and [changelog](CHANGELOG.md).

The [demo guide](DEMO_GUIDE.md) walks through a complete synthetic cancellation review. A sanitized source archive and a Git recovery bundle for this release are stored locally under `local_release/v1.0.0/`. They omit runtime databases, models, and reviewer credentials. The manifest in that directory records the file hashes and verification results. On a fresh checkout, restore the Conda environment and import the verified local embedding model before building the policy index.

## License and attribution

Original project source is licensed under the [MIT License](LICENSE), copyright 2026 Donapati Surya Reddy. Third-party packages and model assets retain their respective licenses. Model weights are not distributed in this repository. See the upstream model pages for [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) and the local hash manifests for required files.

AI-assisted implementation, tests, and documentation by OpenAI Codex from the project owner's specifications.
