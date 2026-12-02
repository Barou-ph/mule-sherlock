# MULE SHERLOCK

Every transaction leaves a clue.

An AI-assisted mule-account investigation platform: transaction ingestion and validation, graph analytics, explainable rule-based scoring, machine-learning triage, candidate transaction paths, investigation cases and evidence-referenced reports for human analysts.

> **Research and demonstration system. Not production-ready.** It runs on synthetic or properly authorized, anonymized data. A risk score or model score is an investigation-prioritization signal, **not** proof that an account is involved in financial crime. Nothing here blocks accounts, freezes funds or makes legal decisions. All accuracy numbers come from synthetic data and say nothing about real-world performance. See [Known limitations](#known-limitations).

## What is implemented

| Area | State | Where | Evidence |
|---|---|---|---|
| Data layer: schemas, validation, preprocessing, quality report | Implemented | `backend/app/data` | `tests/data` |
| Synthetic generator with separate ground-truth labels | Implemented | `backend/app/synthetic` | `tests/synthetic` |
| Transaction graph (MultiDiGraph), 22 documented account features | Implemented | `backend/app/graph` | `tests/graph` |
| Detectors: fan-in, fan-out, rapid pass-through, circular flow, burst, clusters | Implemented | `backend/app/graph/patterns.py` | `tests/graph/test_patterns.py` |
| Explainable 0-100 review-priority score, configurable thresholds | Implemented | `backend/app/graph/scoring.py` | `tests/graph/test_scoring.py` |
| Candidate path search | Implemented (bounded, time-ordered) | `backend/app/graph/paths.py` | `tests/graph/test_paths.py` |
| ML: Isolation Forest, Random Forest, rule baseline, evaluation report | Implemented, account level only | `backend/app/ml` | `tests/test_ml.py`, [docs/ml.md](docs/ml.md) |
| Transaction-level and network-level ML | Not implemented | | |
| REST API with persisted analyses, reports, cases | Implemented | `backend/app/api` | 202 backend tests |
| Evidence-referenced 13-section reports, JSON and HTML export | Implemented | `backend/app/reports` | `tests/test_api_risk_reports.py` |
| Optional language-model narrative (off by default, validated) | Implemented; tested against stubs only, never against a live provider | `backend/app/reports/llm.py` | `tests/test_api_risk_reports.py` |
| PDF report export | Not implemented (HTML prints to PDF) | | |
| Frontend: dashboard, data, accounts, account file, network explorer, case workspace | Implemented | `frontend/` | 38 unit tests, 19 browser scenarios, axe scan |
| Authentication, multi-user access, audit log | Not implemented | | |

Test results at the last run: backend 202 passed; frontend lint and typecheck clean, 38 unit tests passed, production build succeeded; browser workflow 19/19 and accessibility scan passed against a running backend. Performance measurements: [docs/performance.md](docs/performance.md). Security review: [docs/security-review.md](docs/security-review.md).

## Quick start

Tested on Python 3.13 and Node.js 22; other versions are untested. Full guide with environment variables: [docs/installation.md](docs/installation.md).

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

python -m scripts.generate_data --out ../data/synthetic/demo --accounts 500 --transactions 5000 --suspicious-ratio 0.08 --seed 42
python -m scripts.train_model                                # optional: enables model scores (about one minute)
uvicorn app.main:app --reload --port 8000                    # docs at http://127.0.0.1:8000/docs

# Frontend (second terminal)
cd frontend && npm ci && npm run dev                         # http://localhost:3000
```

Without a trained model everything works except model scores, which show as unavailable.

Checks: `cd backend && pytest` · `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` · `cd backend && python -m scripts.benchmark`.

## Repository architecture

```
backend/app/
  api/         routes only: parse input, call services, shape responses
  services/    dataset loading, cached analysis state, serializers, risk detail
  data/        schemas, validation, preprocessing, quality report, adapters
  graph/       builder, features, patterns (detectors), scoring, paths, config
  ml/          dataset, training, metrics, models (bundle), inference, report
  reports/     evidence collector, builder, LLM layer, HTML renderer
  storage/     SQLite: cases, analyses, reports
  synthetic/   generator with separate label files
backend/scripts/   generate_data, run_pipeline, train_model, benchmark
frontend/src/      app (pages), features, components, lib (api client with zod contracts)
docs/              architecture, installation, api-contract, ml, graph-analytics, reports,
                   investigation-workflow, security-review, performance, data-dictionary, synthetic-data
```

More: [docs/architecture.md](docs/architecture.md), [docs/investigation-workflow.md](docs/investigation-workflow.md), [docs/api-contract.md](docs/api-contract.md).

## Known limitations

- **Synthetic data only.** Rules and models were developed and evaluated on one generator. Two rule defaults were adjusted after looking at synthetic results ([graph-analytics.md](docs/graph-analytics.md)); the model's strongest feature, account age, is partly a generator artefact ([ml.md](docs/ml.md)). Real-world accuracy is unknown.
- **Small test set.** The ML test set has 25 positives; differences of a few points are noise. No confidence intervals, no calibration.
- **Known detection gaps.** Single-hop layering chains and accounts that only receive money are missed by rules. Legitimate merchants and payroll accounts can still reach MEDIUM. Clusters merge benign and suspicious accounts through hubs.
- **No transaction direction in the AMLSim sample.** Directional detectors, paths and the model are unavailable for it.
- **Single local user.** No authentication, authorization or audit log. Anyone who can reach the API can read and change cases. Do not expose it to a network.
- **Models are pickles.** Load only models you trained yourself.
- **Scale.** Measured up to about 486,000 transactions (about 33 s for a full analysis). Not tested at millions of rows. The whole dataset is held in memory.
- **Language-model layer untested with a live provider.** Enabling it sends pseudonymised summary statements to the provider you choose.
- **No PDF export, no transaction-level or network-level ML, no streaming ingestion.**

## Recommended future development

1. Evaluate on authorized, anonymized real data with confirmed labels, with out-of-time splits and confidence intervals.
2. Calibrate model scores and add per-model monitoring for drift.
3. Replace the indicative explanations with an established attribution method and validate them with analysts.
4. Improve recall for layering chains (path-aware features) and reduce merchant and payroll false positives with account-type context.
5. Add authentication, roles and an audit trail; move storage from SQLite to a server database.
6. Move heavy analysis to a background worker with incremental graph updates for larger datasets.
7. Add PDF export, transaction-level and graph-neural-network baselines, and an analyst feedback loop.

## Safety notes

* Use synthetic or properly authorized, anonymized data only. Never upload real customer data or bank credentials.
* Cases, analyses, reports and uploads are stored locally (`data/mule_sherlock.db`, `data/uploads/`, `backend/models/`, all git-ignored).
* The platform produces review priorities for human analysts. It does not block accounts, freeze funds or accuse anyone.
