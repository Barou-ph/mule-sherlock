# MULE SHERLOCK — Backend handoff build

**Tagline:** Every transaction leaves a clue.  
**Positioning:** AI-assisted investigation workspace for fintech fraud / AML operations teams.

This delivery reconstructs the application source into a clean folder structure from the uploaded archive. The uploaded ZIP had flattened paths, so the original frontend remained a Next.js starter and is intentionally not represented as a finished UI. This package focuses on a runnable backend, its data, AI integration, API contract, tests, and a concrete handoff brief for the frontend developer.

## What is implemented

- FastAPI service with health, dashboard, account, transaction, network, report, AI investigation, and AI status endpoints.
- AMLSim 10K export is the default runtime dataset: 12,043 accounts, 197,905 directed transfers, 742 accounts with source alerts, and 671 alert-linked transactions. The bundled 250-account / 1,250-transaction dataset remains a fallback demo only.
- CSV normalization for the full AMLSim export (`acct_id`, `orig_acct`, `bene_acct`) and the older sample schema.
- Rule-based review-priority score with explicit reasons.
- NetworkX one-hop account relationship graph, transaction IDs retained on edges.
- OpenAI API integration in the backend (`POST /api/v1/investigations/{account_id}/ask` and `/report/ai`).
- AI prompt constrained to supplied evidence; transaction references are filtered against IDs actually supplied to the model.
- Unit/API smoke tests and deployment configuration.

## Important limitations / truthfulness

1. **OpenAI live inference is not verifiable without your own `OPENAI_API_KEY` and a successful provider request.** The code is integrated; the team must configure the key and perform the live smoke test before claiming AI is working online.
2. The bundled demo data is synthetic, not bank data and not a validated AML benchmark.
3. In the included AMLSim sample transaction schema, `ACCOUNT_ID` and `COUNTER_PARTY_ACCOUNT_NUM` do not establish sender/beneficiary direction. Such relationships are returned as undirected. Do not infer inflow/outflow from that schema.
4. Risk score is a heuristic review-priority score, not probability of guilt, not a trained model probability, and not an automatic account-freeze decision.
5. A mule-like pattern does not establish intent, account rental, coercion, or account takeover. A human investigator must verify context.

## Repository layout

```text
mule-sherlock/
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   ├── core/config.py
│   │   ├── services/
│   │   │   ├── ai_service.py
│   │   │   ├── data_loader.py
│   │   │   ├── graph_engine.py
│   │   │   ├── investigation_engine.py
│   │   │   └── risk_engine.py
│   │   └── main.py
│   ├── data/synthetic/
│   ├── tests/test_api.py
│   ├── requirements.txt
│   └── .env.example
├── data/amlsim_10k/            # default AMLSim dataset (5 CSV files)\n├── data/synthetic/             # fallback demo CSVs
├── docs/
├── frontend/                   # API client starter + FE handoff docs
├── scripts/generate_demo_data.py
└── render.yaml
```

## Run locally (Windows PowerShell)

```powershell
cd D:\Downloads\mule-sherlock\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MULE_DATA_DIR = "..\data"
$env:CORS_ORIGINS = "http://localhost:3000"
$env:OPENAI_API_KEY = "YOUR_KEY"  # needed only for live AI endpoints
$env:OPENAI_MODEL = "gpt-4o-mini"
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs` for Swagger and `http://127.0.0.1:8000/api/v1/health` for health.

Without `OPENAI_API_KEY`, all non-AI endpoints work. AI endpoints return HTTP 503 with an explicit configuration message; they do not return a fake answer.

## Run tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
```

## Environment variables

| Variable | Required | Description |
|---|---:|---|
| `OPENAI_API_KEY` | For AI | Secret key; backend only; never expose to browser or commit |
| `OPENAI_MODEL` | No | Defaults to `gpt-4o-mini` |
| `CORS_ORIGINS` | For hosted FE | Comma-separated exact frontend origins |
| `MULE_DATA_DIR` | No | Dataset directory; local default resolves to repository `data/` |

## Deployment

The `render.yaml` uses `backend` as Render root directory and a backend-local `data/` copy so the service has the synthetic dataset in its build context. Set `CORS_ORIGINS` to the deployed frontend origin and set `OPENAI_API_KEY` in Render Environment. Keep the key secret. Verify `/api/v1/health`, `/api/v1/meta/ai-status`, and one live `/ask` request after deployment.

## Frontend handoff

Read `docs/FRONTEND_HANDOFF.md` and `docs/API_CONTRACT.md`. A typed fetch client is provided in `frontend/src/lib/api.ts`.

## Assets, third-party libraries, and AI disclosure

- Dataset: AMLSim synthetic transaction data in `data/amlsim_10k/`; the small project-generated demo data remains a fallback. The AMLSim account export includes synthetic identity-like columns; the backend normalizer intentionally does not expose names, addresses, birth dates, or SSNs.
- AMLSim: the uploaded archive contained IBM AMLSim source/sample assets, but its paths were flattened by the ZIP process. This reconstructed delivery does not claim the AMLSim source tree is part of the runnable application. The current full AMLSim export is loaded automatically from `data/amlsim_10k/`. The older sample schema remains supported from `data/raw/sample/`.
- Backend libraries: FastAPI, Uvicorn, pandas, NetworkX, Pydantic, OpenAI Python SDK, python-dotenv; tests use pytest and HTTPX. Respect each dependency's license.
- AI service: OpenAI API called server-side; configured model defaults to `gpt-4o-mini`. The code uses a constrained prompt and validates returned evidence IDs against the supplied transaction IDs.
- Development assistance: disclose the AI coding assistants actually used by your team in the final competition README. Do not claim a tool was used if it was not.
