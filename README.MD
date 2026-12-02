# MULE SHERLOCK

**Every transaction leaves a clue.**

Mule Sherlock is an AI-assisted investigation workspace for financial-crime operations analysts. It combines transaction ingestion, explainable review-priority scoring, network exploration, candidate transaction paths, investigation cases and an evidence-grounded AI copilot.

> **Research and demonstration system.** The bundled AMLSim and synthetic datasets are synthetic. A risk score prioritizes human review; it is not proof of financial crime or a probability of guilt. Candidate paths show time-ordered account connections, not proof that the same funds moved. The system does not block accounts or make legal decisions.

## What is included

- FastAPI backend with dashboard, accounts, transactions, network, candidate paths, dataset management, investigation cases and report endpoints.
- AMLSim 10K is the default dataset: 12,043 accounts and 197,905 directed transactions.
- A separate synthetic demo dataset and CSV upload/validation workflow.
- Rule-based explainable scoring; source alert/SAR metadata is excluded from scoring.
- SQLite-backed local investigation cases, notes and evidence references.
- Backend-only OpenAI integration for Sherlock AI copilot and AI-enhanced reports.
- Next.js frontend with dashboard, accounts, account investigation, network explorer, dataset manager and investigation workspace.

## Requirements

- Python 3.11 recommended.
- Node.js 22 or compatible current LTS and npm.
- OpenAI API key only if you want live AI inference. ChatGPT subscriptions do not include OpenAI API credits; API usage is billed separately.

## Run locally (Windows PowerShell)

### 1. Backend

```powershell
cd D:\Downloads\mule-sherlock\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# From backend/, point to the repository's data folder
$env:MULE_DATA_DIR = "..\data"
$env:CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"
# Optional: set your key in backend/.env; never expose it in frontend variables
# Copy .env.example to .env and add OPENAI_API_KEY there

python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

API docs: `http://127.0.0.1:8001/docs`  
Health: `http://127.0.0.1:8001/api/v1/health`

### 2. Frontend (new terminal)

```powershell
cd D:\Downloads\mule-sherlock\frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. The frontend defaults to backend port `8001`; change `NEXT_PUBLIC_API_BASE_URL` in `frontend/.env.local` if needed. If Next.js uses port 3001 because 3000 is occupied, the backend CORS default also allows localhost:3001.

### 3. Run tests

Backend:

```powershell
cd D:\Downloads\mule-sherlock\backend
.\.venv\Scripts\Activate.ps1
$env:MULE_DATA_DIR = "..\data"
pytest -q
```

Frontend:

```powershell
cd D:\Downloads\mule-sherlock\frontend
npm run lint
npm run typecheck
npm test
npm run build
```

## Environment variables

| Variable | Location | Purpose |
|---|---|---|
| `MULE_DATA_DIR` | Backend | Dataset root; local default is repository `data/` |
| `OPENAI_API_KEY` | Backend only | Enables live AI inference |
| `OPENAI_MODEL` | Backend | Defaults to `gpt-4o-mini` |
| `CORS_ORIGINS` | Backend | Comma-separated frontend origins |
| `MAX_UPLOAD_BYTES` | Backend | Maximum CSV upload size per file; default 25 MiB |
| `MULE_DB_PATH` | Backend | Optional SQLite case database path |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Backend origin without `/api/v1`; local default `http://127.0.0.1:8001` |

## Repository map

```text
backend/app/api/           FastAPI route modules
backend/app/data/          Canonical schemas, validation and quality pipeline
backend/app/services/      AMLSim loader, scoring, graph, AI and serializers
backend/app/graph/         Candidate transaction path search
backend/app/storage/       Local SQLite investigation cases
backend/tests/             Backend tests
frontend/src/app/          Next.js routes
frontend/src/features/     Dashboard, accounts, data, network and investigations UI
data/amlsim_10k/           Default AMLSim 10K dataset
 data/synthetic/demo/      Bundled synthetic demo data
docs/                      API contract, dataset notes and QA checklist
```

## Important limitations

- No authentication, roles or multi-user access control; uploaded datasets and cases are stored locally by the backend.
- Hosted deployments need persistent storage if uploaded datasets and SQLite cases must survive redeploys. The included Render blueprint is a starter, not a configured persistent-disk deployment.
- The scoring engine is a transparent rules-based MVP, not a trained machine-learning model.
- AI analysis is advisory, grounded only in evidence supplied to the backend, and must be reviewed by a human analyst.
- Do not upload real customer data unless the deployment is appropriately authorized and secured.

For applying this integration to the in-progress Git merge, follow [MERGE_RESOLUTION_GUIDE.md](MERGE_RESOLUTION_GUIDE.md).

See [docs/API_CONTRACT.md](docs/API_CONTRACT.md), [docs/dataset.md](docs/dataset.md), [docs/QA_CHECKLIST.md](docs/QA_CHECKLIST.md), and [frontend/README.md](frontend/README.md).
