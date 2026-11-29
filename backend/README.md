# Mule Sherlock Backend

## Local run (PowerShell)
```powershell
cd D:\Downloads\mule-sherlock\backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open http://127.0.0.1:8000/docs.

## Dataset
Put AMLSim `accounts.csv` and `tx.csv` under `data/raw/sample/` at repository root.
The sample schema with `ACCOUNT_ID` and `COUNTER_PARTY_ACCOUNT_NUM` is treated as
an undirected relationship because it does not explicitly specify sender/beneficiary.
The standard AMLSim schema with `orig_acct` and `bene_acct` is treated as directed.

If the AMLSim files are absent, generate a clearly labeled synthetic demo dataset:
```powershell
cd D:\Downloads\mule-sherlock
python scripts\generate_demo_data.py
```

## Deployment
Render can deploy the backend with `backend/render.yaml` or manual settings:
- Root Directory: `backend`
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- `MULE_DATA_DIR`: set to `../data` (adjust if using a separate mounted data directory)
- `CORS_ORIGINS`: deployed Vercel frontend origin

This MVP uses deterministic rule-based risk prioritization, not an LLM. Do not describe its report as AI-generated until a grounded LLM provider is integrated.
