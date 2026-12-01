# Mule Sherlock Backend

## Local run (Windows PowerShell)

From the repository root:

```powershell
cd D:\Downloads\mule-sherlock\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MULE_DATA_DIR = "..\data"
$env:CORS_ORIGINS = "http://localhost:3000"
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs`.

## Dataset selection

The backend automatically prefers the full AMLSim export at `data/amlsim_10k/`:
- `accounts.csv`
- `transactions.csv`
- `alert_accounts.csv`
- `alert_transactions.csv`
- `sar_accounts.csv`

The API normalizes `orig_acct` as sender and `bene_acct` as beneficiary, preserving directed transaction flow and ISO timestamps. It exposes source alert/SAR indicators as metadata only; those labels are not used in the risk score.

If the full export is absent, the loader falls back to the older AMLSim sample schema at `data/raw/sample/`, then to the small project-generated synthetic demo dataset at `data/synthetic/`.

## Tests

```powershell
pytest -q
```

Tests assert the expected AMLSim account and transaction totals, directed graph semantics, alert metadata counts, API flows, and the AI-unconfigured response.

## Deployment

Use the repository-root `render.yaml` blueprint (not this folder as the Render root). It installs `backend/requirements.txt`, starts the API from `backend/`, and mounts `data/` from the same repository build context. Set `OPENAI_API_KEY` and `CORS_ORIGINS` in the hosting environment. Keep secrets server-side.
