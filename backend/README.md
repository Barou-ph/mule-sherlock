# Mule Sherlock Backend

## Local run
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
pytest
```

Open http://127.0.0.1:8000/docs.

## Dataset
The API loads, in order of priority:

1. AMLSim-style `accounts.csv` and `tx.csv` under `data/raw/sample/` (optional). The adapter in
   `app/data/adapters.py` is **unverified against real AMLSim output**; no AMLSim files are in this repository.
   The sample schema with `ACCOUNT_ID` and `COUNTER_PARTY_ACCOUNT_NUM` is treated as undirected because it does
   not specify sender and beneficiary; `orig_acct` / `bene_acct` is treated as directed.
2. The committed synthetic demo dataset in `data/synthetic/demo/`.

Both go through the same validation pipeline. Regenerate the demo data with:
```bash
python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42
```
See `docs/data-dictionary.md` and `docs/synthetic-data.md`.

## Deployment
Render can deploy the backend with `backend/render.yaml` or manual settings:
- Root Directory: `backend`
- Build: `pip install -r requirements.txt` (runtime only; use requirements-dev.txt for tests)
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- `MULE_DATA_DIR`: set to `../data` (adjust if using a separate mounted data directory)
- `CORS_ORIGINS`: deployed Vercel frontend origin

This MVP uses deterministic rule-based risk prioritization, not an LLM. Do not describe its report as AI-generated until a grounded LLM provider is integrated.

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated origins allowed to call the API |
| `MULE_DB_PATH` | `data/mule_sherlock.db` | SQLite file for investigation cases |
| `MULE_MAX_UPLOAD_BYTES` | `26214400` (25 MiB) | Size limit per uploaded CSV file |

Uploaded datasets are stored under `data/uploads/ds_<hash>/`, and the active one is recorded in `data/uploads/active.json`. Both locations and the case database are git-ignored. The endpoints are listed in [../docs/api-contract.md](../docs/api-contract.md). The active dataset (the committed synthetic demo by default) is the one every analysis endpoint uses, so activating an upload re-runs validation, scoring and graph building on it.
