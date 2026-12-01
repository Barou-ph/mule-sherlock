# MULE SHERLOCK

Every transaction leaves a clue.

An AI-assisted mule-account investigation platform: transaction ingestion, validation, graph analytics, explainable risk scoring and evidence-based reports for human analysts.

> **Research and demonstration system.** It runs on synthetic or properly authorized, anonymized data. A risk score is an investigation-prioritization signal, **not** proof that an account is involved in financial crime. Nothing here blocks accounts or makes legal decisions.

## Status

Under development, built phase by phase. Phases: data layer (done), graph and rules, ML, API, frontend (done, first version), reports, QA.

| Area | State |
|---|---|
| Data layer: schemas, validation, preprocessing, quality report | Implemented (Phase 1) |
| Synthetic data generator with separate ground-truth labels | Implemented (Phase 1) |
| Rule-based scoring, ego-network API | MVP, to be rebuilt in Phase 2 |
| Graph pattern detection | Not implemented |
| Candidate path search | Early version: time-ordered paths in a window, bounded search |
| Machine learning | Not implemented |
| API for the frontend: datasets and upload, network, transactions, candidate paths, cases | Implemented (111 backend tests) |
| Frontend: dashboard, data management, accounts, account file, network explorer, case workspace | Implemented, first version (see [frontend/README.md](frontend/README.md)) |
| Investigation reports | Deterministic, evidence-grounded case brief with HTML, JSON and print export |

## Tech stack

Backend: Python, FastAPI, pandas, NumPy, NetworkX (scikit-learn arrives with the ML phase).
Frontend: Next.js, React, TypeScript, Cytoscape.js, Recharts.

## Quick start (backend)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# 1. Generate a reproducible synthetic dataset (accounts, transactions, separate labels)
python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42

# 2. Validate + preprocess + data quality report
python -m scripts.run_pipeline --accounts ../data/synthetic/demo/accounts.csv \
    --transactions ../data/synthetic/demo/transactions.csv \
    --labels ../data/synthetic/demo/labels_accounts.csv \
    --labels-transactions ../data/synthetic/demo/labels_transactions.csv --out ../data/processed/demo

# 3. Run the API (docs at http://127.0.0.1:8000/docs)
uvicorn app.main:app --reload --port 8000

# 4. Tests
pytest
```

Details: [docs/data-dictionary.md](docs/data-dictionary.md), [docs/synthetic-data.md](docs/synthetic-data.md), [docs/api-contract.md](docs/api-contract.md).

## Frontend

```bash
cd frontend && npm ci && npm run dev      # http://localhost:3000 (backend on :8000)
```

Set `NEXT_PUBLIC_API_BASE_URL` (see `frontend/.env.example`) if the API is elsewhere, and `CORS_ORIGINS` on the backend if the UI is not on `http://localhost:3000`. Checks: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`. Details and known limitations: [frontend/README.md](frontend/README.md).

## Safety notes

* Use synthetic or properly authorized, anonymized data only. Never upload real customer data or bank credentials.
* Cases and uploads are stored locally (`data/mule_sherlock.db`, `data/uploads/`, both git-ignored) and are single-user.
* The platform produces review priorities for human analysts. It does not block accounts, freeze funds or accuse anyone.
