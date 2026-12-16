# ResolveAI v0.2.0

ResolveAI is a local, deterministic LangGraph workflow for synthetic e-commerce order support. One graph classifies requests using rules, reads customer-scoped SQLite records, and composes fixed responses.

## Launch

From the project root, use the existing Conda environment. On a fresh machine, create it with `conda env create -f environment.yml`. For an existing v0.1 environment, run `conda env update -f environment.yml` once to add the SQLite checkpointer.

```sh
conda activate resolveai
python -m resolveai.db
python -m streamlit run resolveai/frontend/app.py --server.port 8501
```

Open [Streamlit on loopback](http://127.0.0.1:8501). In Customer Support Chat, select Mira Sen, start a conversation and try `Status R-1001`, then `What items are in it?`. Try `Status R-1002` to see the generic unavailable response. The synthetic identity selector is for demonstration only and provides no production authentication.

The Agent Workflow Inspector shows the latest turn's node sequence, routing decisions, redacted tool inputs and results, elapsed workflow time, validation codes, and final response. Audit Logs lists up to 100 redacted events for the active conversation. Order Management uses the same customer scope.

Save the private resume code from the sidebar if you want to resume after a server or browser restart. Select the same demo customer and enter the saved code. Reset opens a fresh conversation and revokes the old code. Runtime checkpoints, including synthetic chat text, stay in the Git-ignored runtime directory. Use synthetic data only.

The separate health API can run in another activated terminal.

```sh
python -m uvicorn resolveai.api.main:app --host 127.0.0.1 --port 8000
```

Use [health](http://127.0.0.1:8000/health) and [database readiness](http://127.0.0.1:8000/ready). Readiness checks the business database. Stop each server with Ctrl+C.

## Verify

```sh
conda activate resolveai
python -m pip check
python -m pytest -q
python -m resolveai.evaluation
```

See the [architecture](PROJECT_ARCHITECTURE.md), [verified scenarios and handoff](SESSION_HANDOFF.md), and [changelog](CHANGELOG.md).

AI-assisted implementation, tests, and documentation by OpenAI Codex from the project owner's specifications.
