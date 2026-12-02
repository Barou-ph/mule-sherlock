# Architecture

```
CSV files ──► data layer ──► cached analysis ──► API ──► frontend
(upload / generator)  validation, preprocessing   features, detectors,   FastAPI    Next.js
                      quality report              rule score, ML score
```

## Backend layers

| Layer | Folder | Rule |
|---|---|---|
| Routes | `app/api` | Parse and validate input, call a service, shape the response. No business logic |
| Schemas | `app/schemas`, pydantic models in routes | Request and response validation |
| Services | `app/services` | Dataset loading (cached by file time), analysis state (cached by dataset and model), serialization, risk detail |
| Data access | `app/data`, `app/storage` | Validation pipeline; SQLite for cases, analyses and reports |
| Graph | `app/graph` | Graph construction, features, detectors, scoring, candidate paths. Pure functions of dataframes and a config |
| ML | `app/ml` | Features and labels, training, metrics, bundle persistence, inference. Training never runs in the API |
| Investigation logic | `app/services/investigation_engine.py`, `app/storage/investigations.py` | Cases, notes, evidence references |
| Reports | `app/reports` | Evidence collection, report assembly, validation, LLM layer, HTML rendering |
| Config | `app/core/config.py`, `app/graph/config.py`, `app/ml/config.py` | Environment variables; detection and training parameters |

## Data flow

1. Raw CSV is read as text and validated against the canonical schema. Invalid rows are rejected with a reason and reported; nothing is dropped silently. Only `COMPLETED` transactions enter the analysis tables.
2. `analyze` computes account features, runs the detectors and scores every account. Result: one `AnalysisResult` with the scored frame, the features, every finding with its transaction ids, and the per-account score breakdown.
3. If a trained model exists and the dataset has direction, `attach_ml` adds model scores. The model sees only features, never rule scores or labels.
4. The API serves slices of that result. Account risk detail resolves transaction ids to records from the dataset, so evidence is never copied.
5. Reports collect evidence items with stable ids, build 13 sections from them, validate that every fact cites existing evidence, and store the JSON.

## Contracts and invariants

- Ground-truth labels live in separate files and are never returned by any endpoint (tests enforce this).
- A risk score is a review priority. Every point comes from a named rule with cited transactions.
- A candidate path is a time-ordered chain of real transactions, not proof that the same funds moved.
- The frontend parses every response with zod schemas that mirror `docs/api-contract.md`; contract drift shows as an error, not as wrong data.

## State and persistence

In-memory: loaded dataset and analysis (recomputed when the active dataset or model changes). On disk: `data/mule_sherlock.db` (cases, analyses, reports), `data/uploads/` (uploaded datasets and the active-dataset pointer), `backend/models/current/` (model, metadata, evaluation). All are single-user, local and git-ignored.
