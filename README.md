# ResolveAI v0.1.0

Local e-commerce support demo with synthetic INR orders. Explore a read-only store in Streamlit and check SQLite readiness with FastAPI. No model, chat, retrieval or business action runs in this release.

## Run locally

Run all commands from the repository root. On a fresh machine with Conda, create the environment once with `conda env create -f environment.yml`. The file pins direct Python packages. Transitive versions can vary.

In terminal one, initialize the database and launch [Streamlit](http://127.0.0.1:8501).

```sh
conda activate resolveai
python -m resolveai.db
python -m streamlit run resolveai/frontend/app.py --server.port 8501
```

Overview reads counts and order status from SQLite. In Order Management, select processing and R-1005. One laptop stand and two cables total ₹2,497.00. Help Center works even without a database. The seven planned pages only describe future work.

In terminal two, launch the independent API.

```sh
conda activate resolveai
python -m uvicorn resolveai.api.main:app --host 127.0.0.1 --port 8000
```

[Health](http://127.0.0.1:8000/health) checks the process. [Readiness](http://127.0.0.1:8000/ready) returns 200 for a validated database and 503 when unavailable or invalid. Stop each server with Ctrl+C.

## Verify

```sh
conda activate resolveai
python -m pip check
python -m pytest -q
```

The tests use temporary stores and a deterministic LangGraph node. No credentials, external APIs or model downloads are needed to run the demo. Keep servers on loopback. Never import real customer data. Runtime files and secrets stay outside Git.

See [architecture](PROJECT_ARCHITECTURE.md), [handoff](SESSION_HANDOFF.md) and [changes](CHANGELOG.md).

AI-assisted implementation, tests and documentation by OpenAI Codex from the project owner's Phase 1 specification.
