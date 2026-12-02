# Mule Sherlock integration and verification report — 2026-12-01

## Integrated product scope

The integrated source combines the AMLSim 10K backend with the Next.js frontend, dataset ingestion and quality pipeline, network and candidate-path APIs, local investigation cases, and an account-level Sherlock AI copilot panel.

## Default dataset

The runtime default is `data/amlsim_10k/`:
- 12,043 accounts
- 197,905 directed transactions
- 742 accounts with source alert relationships
- 737 SAR-labelled account records
- 671 alert-linked transactions

The bundled synthetic demo is separately selectable. Uploaded CSV datasets are validated, normalized, and stored under `data/uploads/`. Source alert/SAR labels are metadata only and are excluded from the heuristic risk score and from the LLM evidence bundle.

## Integrated backend capabilities

- Dashboard summary and daily/weekly timeseries.
- Account list, search, filters, sorting, details, transactions and risk report.
- Per-account and overview network graphs with bounded node counts and transaction aggregation.
- Global transaction filtering, sorting and pagination.
- Candidate transaction path search when direction is known.
- Dataset listing, validation, upload, activation and quality reports.
- SQLite-backed investigation cases, accounts, notes, evidence and case briefs.
- OpenAI-backed account copilot and AI report endpoints; API credentials remain backend-only.

## Frontend capabilities

- Dashboard and risk distribution.
- Dataset management and CSV upload/validation.
- Account list and account investigation pages.
- Network explorer and candidate path finder.
- Investigation case list and workspace.
- Sherlock AI copilot panel on account detail pages.

## Verification in the review environment

- Backend pytest suite: **109 passed**.
- Python `compileall`: passed.
- Manual API smoke checks covered health, summary, timeseries, account list/detail, global and per-account transactions, account and overview networks, candidate paths, deterministic reports, AI status, expected HTTP 503 when AI credentials are absent, datasets, quality report, investigation creation, notes and case brief.
- Synthetic dataset activation and return to AMLSim 10K were checked.
- Frontend dependency installation and Next.js lint/typecheck/build could not be completed in this environment because npm registry access timed out. Run `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` on the team's machine before final submission.
- Live OpenAI inference was not re-tested in this review environment because no project API key was supplied. Configure a valid backend `OPENAI_API_KEY` and perform a live smoke test before claiming hosted AI availability.
- No public deployment or deployed-browser E2E test is claimed.

## Product limitations

The score is a transparent rules-based review-priority heuristic, not a trained probability or a finding of guilt. Candidate paths show time-ordered account connections, not that the same funds moved. Local cases and uploaded datasets have no authentication or multi-user access control. Hosted deployments need persistent storage if those records must survive redeploys.
