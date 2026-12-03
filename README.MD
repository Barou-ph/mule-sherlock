# MULE SHERLOCK

**Every transaction leaves a clue.**

Mule Sherlock is an AI-assisted investigation workspace for financial-crime operations analysts. It combines transaction ingestion and validation, graph analytics, explainable review-priority scoring, optional ML triage, network exploration, candidate transaction paths, investigation cases, evidence-referenced reports, and an evidence-grounded AI copilot.

> **Research and demonstration system.** The bundled AMLSim and synthetic datasets are synthetic. A risk score prioritizes human review; it is not proof of financial crime or a probability of guilt. Candidate paths show time-ordered account connections, not proof that the same funds moved. The system does not block accounts or make legal decisions.

## What is included

- FastAPI backend with dashboard, accounts, transactions, network, candidate paths, dataset management, investigation cases, explainable risk (`/accounts/{id}/risk`), and report endpoints (`/reports`).
- AMLSim 10K is the default dataset: 12,043 accounts and 197,905 directed transactions (`data/amlsim_10k/`).
- A separate synthetic demo dataset (`data/synthetic/demo/`) and CSV upload/validation workflow.
- Graph analytics (`backend/app/graph/`): fan-in, fan-out, rapid pass-through, circular flow, burst activity, clusters, and explainable 0–100 review-priority scoring.
- Optional ML layer (`backend/app/ml/`): Isolation Forest and Random Forest account-level triage when a trained bundle is present.
- SQLite-backed local investigation cases, notes, evidence references, and 13-section JSON/HTML reports.
- Backend-only OpenAI integration for Sherlock AI copilot and AI-enhanced reports.
- Next.js frontend with MoMo Anti-Fraud theme, Vietnamese/English (`VI` / `EN`) language switcher, dashboard, accounts, account investigation, network explorer, dataset manager, and investigation workspace.

## Deploy the public demo

GitHub hosts the source. Render runs Next.js and FastAPI as one web service. The website and `/api/v1` share the same HTTPS address.

1. Push the deployment files to `main` on GitHub.
2. Click **Deploy to Render**, sign in, and allow Render to access `Barou-ph/mule-sherlock` on GitHub. Create the Blueprint from `main` using the root `render.yaml`.
3. Once the service is live, open its `*.onrender.com` URL and share that address. `/api/v1/health` should report `status: ok`, 12,043 accounts and 197,905 transactions from IBM AMLSim 10K. New commits on `main` trigger a redeploy.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2FBarou-ph%2Fmule-sherlock)

The free demo starts with IBM AMLSim 10K. The smaller synthetic demo is available in the Data page. The chatbox can rank active accounts within a date range, explain rule scores with transaction evidence, and trace candidate paths between two accounts. Try asking about the last 7 days of the dataset. Expand a transaction ID to check the original record, then use **Prepare investigation draft** to review and save a case. The Render image trains and packages the account-ranking model from the synthetic training pipeline during the build. For model-generated answers, set `OPENAI_API_KEY` in the Render service environment and redeploy. Visitors share the same demo state. Use synthetic data for uploads and notes. Render's free service sleeps when idle and its temporary storage can reset on restart or redeploy.

To run the same container locally with Docker, use these commands and open `http://localhost:10000`.

```powershell
docker build -t mule-sherlock .
docker run --rm -p 127.0.0.1:10000:10000 mule-sherlock
```

## Requirements

- Python 3.11+ (3.12/3.13 compatible).
- Node.js 22 or compatible current LTS and npm.
- OpenAI API key only if you want live AI inference (`OPENAI_API_KEY` in `backend/.env`).

## Run locally (Windows PowerShell)

### 1. Backend (`http://127.0.0.1:8001`)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

$env:MULE_DATA_DIR = "..\data"
$env:CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

- API docs: `http://127.0.0.1:8001/docs`
- Health: `http://127.0.0.1:8001/api/v1/health`

### 2. Frontend (new terminal, `http://localhost:3000`)

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. The frontend defaults to `http://127.0.0.1:8001`; change `NEXT_PUBLIC_API_BASE_URL` in `frontend/.env.local` if you run the backend on another port.

### 3. Run tests

Backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:MULE_DATA_DIR = "..\data"
pytest -q
```

Frontend:

```powershell
cd frontend
npm run lint
npm run typecheck
npm test
npm run build
```

## Environment variables

| Variable | Location | Purpose |
|---|---|---|
| `MULE_DATA_DIR` | Backend | Dataset root; local default is `backend/data`, set `..\data` for repo `data/` |
| `OPENAI_API_KEY` | Backend only | Enables live AI inference |
| `OPENAI_MODEL` | Backend | Defaults to `gpt-4o-mini` |
| `CORS_ORIGINS` | Backend | Comma-separated frontend origins |
| `MAX_UPLOAD_BYTES` / `MULE_MAX_UPLOAD_BYTES` | Backend | Maximum CSV upload size per file; default 25 MiB |
| `MULE_DB_PATH` | Backend | Optional SQLite case database path |
| `MULE_MODEL_DIR` | Backend | Optional trained ML model bundle directory |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Backend origin without `/api/v1`; local default `http://127.0.0.1:8001` |

## Repository map

```text
backend/app/api/           FastAPI route modules
backend/app/data/          Canonical schemas, validation and quality pipeline
backend/app/graph/         Features, detectors, scoring, candidate transaction path search
backend/app/ml/            Isolation Forest, Random Forest, inference bundle
backend/app/reports/       Evidence-referenced 13-section reports and HTML renderer
backend/app/services/      Dataset loader, cached analysis state, graph, AI and serializers
backend/app/storage/       Local SQLite investigation cases and artifacts
backend/tests/             Backend tests
frontend/src/app/          Next.js routes
frontend/src/features/     Dashboard, accounts, data, network and investigations UI
data/amlsim_10k/           Default AMLSim 10K dataset
data/synthetic/demo/       Bundled synthetic demo data
docs/                      API contract, dataset notes and QA checklist
```

## Safety & limitations

- Use synthetic or properly authorized, anonymized data only. Never upload real customer data or bank credentials.
- No authentication, roles or multi-user access control; uploaded datasets, cases, reports and models are stored locally and git-ignored.
- The platform produces review priorities for human analysts; it does not block accounts, freeze funds, or make legal decisions.
