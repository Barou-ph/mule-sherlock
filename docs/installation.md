# Installation and configuration

## Requirements

Tested on Python 3.13 and Node.js 22 (other versions untested). The demo size needs well under 1 GB of memory.

## Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42
python -m scripts.train_model                            # optional, about one minute, writes backend/models/current
uvicorn app.main:app --reload --port 8000
```

Interactive API documentation (OpenAPI): `http://127.0.0.1:8000/docs`.

## Frontend

```bash
cd frontend
npm ci
cp .env.example .env.local        # only needed if the API is not at http://127.0.0.1:8000
npm run dev                        # http://localhost:3000
npm run build && npm run start     # production mode
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated origins allowed to call the API |
| `MULE_DATA_DIR` | `<repo>/data` | Datasets, uploads, database |
| `MULE_DB_PATH` | `<data>/mule_sherlock.db` | SQLite file for cases, analyses, reports |
| `MULE_MODEL_DIR` | `<repo>/backend/models/current` | Trained model directory |
| `MULE_MAX_UPLOAD_BYTES` | 26214400 (25 MiB) | Maximum size per uploaded CSV file |
| `MULE_LLM_ENABLED` | `false` | Turn on the optional language-model narrative |
| `MULE_LLM_BASE_URL`, `MULE_LLM_MODEL`, `MULE_LLM_API_KEY` | empty | OpenAI-compatible chat endpoint. Keep the key in your shell, never in a file in the repository |
| `NEXT_PUBLIC_API_BASE_URL` (frontend) | `http://127.0.0.1:8000` | Where the browser finds the API. Public by design: never put a secret here |

## Commands

| Task | Command |
|---|---|
| Generate data | `python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --seed 42` (see [synthetic-data.md](synthetic-data.md)) |
| Validate a dataset offline | `python -m scripts.run_pipeline --accounts A.csv --transactions T.csv --out ../data/processed/x` |
| Train and evaluate | `python -m scripts.train_model [--docs-out ../docs/ml-evaluation]` (see [ml.md](ml.md)) |
| Benchmark | `python -m scripts.benchmark [--sizes 500:5000,10000:100000]` (see [performance.md](performance.md)) |
| Backend tests | `cd backend && pytest` |
| Frontend checks | `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` |

## Troubleshooting

- *"No dataset found"*: run the generate command above.
- *Model scores show as unavailable*: run `python -m scripts.train_model`, then reload. Datasets without transaction direction never get model scores.
- *Browser shows a network or CORS error*: check that the backend runs and that `CORS_ORIGINS` contains the exact origin of the UI.
