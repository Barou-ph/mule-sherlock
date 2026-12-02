# Mule Sherlock backend

## Run locally (Windows PowerShell)

```powershell
cd D:\Downloads\mule-sherlock\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MULE_DATA_DIR = "..\data"
$env:CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Swagger: `http://127.0.0.1:8001/docs`.

## Data sources

The default active dataset is `data/amlsim_10k/` (12,043 accounts and 197,905 directed transactions). The dataset manager also exposes the bundled synthetic demo and validated user uploads. Source SAR/alert labels are metadata only and are excluded from the risk score. Identity-like columns such as names, addresses and SSN-shaped fields are not exposed by API responses.

The older AMLSim sample schema (`ACCOUNT_ID` plus `COUNTER_PARTY_ACCOUNT_NUM`) is treated as undirected. Full AMLSim output with `orig_acct` and `bene_acct` is treated as directed.

## AI configuration

Copy `.env.example` to `.env` and set `OPENAI_API_KEY` to enable the real backend AI copilot. Never put the key in a `NEXT_PUBLIC_*` variable or commit `.env`. Without a key, AI endpoints return HTTP 503; non-AI functionality remains available.

## Tests

```powershell
$env:MULE_DATA_DIR = "..\data"
pytest -q
```

## Deployment

Use the repository-root `render.yaml` blueprint. Configure `OPENAI_API_KEY` and `CORS_ORIGINS` in the hosting environment. Add persistent storage before relying on local SQLite cases or uploaded datasets in production.
