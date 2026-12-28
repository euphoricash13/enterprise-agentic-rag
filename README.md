# Enterprise Agentic RAG Platform

A distributed multi-agent RAG backend built with **Python**, **Django REST Framework**, **LangGraph**, **Neo4j**, and **Pydantic** strict JSON schema contracts.

## Features
- **Interactive Demo Playground (`/demo/` and `/`)**: Switch caller RBAC roles (`Viewer L1`, `Engineer L2`, `Security L3`, `Admin L4`), inspect accessible vs. restricted documents, run multi-hop queries, ingest custom documents, and copy strict JSON payloads or cURL commands.
- **LangGraph Reasoning Loops**: Query decomposition, iterative hybrid retrieval, evidence verification, fallback routing, and grounded synthesis.
- **Hybrid Knowledge Layer**: Neo4j knowledge graph (with automatic SQLite-hydrated in-memory fallback when `NEO4J_URI` is unset) + vector similarity retrieval.
- **Role-Based Access Control (RBAC)**: Least-privilege document and graph filtering enforced prior to LLM context injection.
- **Strict JSON Schema Contracts**: Pydantic `AgentResponse` validation on every API response (`GET /api/v1/schema/`).
- **Automated Evaluation Suite**: Benchmarks multi-hop grounding, citation accuracy, and RBAC enforcement.

## Quickstart (Local Python)

```bash
uv venv
uv pip install -e ".[dev]"
python manage.py migrate
pytest
python evals/eval_suite.py
python manage.py runserver 127.0.0.1:8000
```

Then open **http://127.0.0.1:8000/demo/** in your browser. The first visit auto-seeds the 6-document enterprise demo corpus.

## API Endpoints
- `GET /` or `GET /demo/` — Interactive demo playground UI
- `GET /api/v1/health/` — Service status, LLM provider, graph backend, and indexed document count
- `GET /api/v1/schema/` — `AgentResponse` strict JSON Schema contract
- `GET /api/v1/documents/?roles=viewer,engineer` — RBAC-filtered list of accessible documents and restricted count
- `POST /api/v1/demo/seed/` — Idempotently re-seed the 6-document enterprise demo corpus
- `POST /api/v1/ingest/` — Ingest a document with RBAC metadata and optional graph relations
- `POST /api/v1/query/` — Run the LangGraph multi-hop agent

### Sample cURL
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/query/" \
  -H "Content-Type: application/json" \
  -d '{"query":"How does EdgeGateway connect to HSMRootKey and how is LedgerPostgres encrypted?","user_id":"demo-user","roles":["viewer","engineer","security"]}'
```

## Push to GitHub & Get a Live Demo Link (Render)
1. Push this repository to GitHub:
   ```bash
   git init
   git add .
   git commit -m "Initial Enterprise Agentic RAG demo"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```
2. On [Render](https://render.com/), choose **New + → Blueprint**, connect the repo (it detects `render.yaml` and `Dockerfile` automatically), and click **Apply**.
3. Once deployed, share your live URL (`https://<your-service>.onrender.com/demo/`) and health check (`https://<your-service>.onrender.com/api/v1/health/`).

## Docker Compose (with Neo4j)
```bash
docker compose up --build
```
