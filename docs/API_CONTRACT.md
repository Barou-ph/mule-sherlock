# Mule Sherlock API contract

Base path: `/api/v1`; interactive OpenAPI documentation at `/docs`. Errors use FastAPI's `{"detail": ...}` body. CSV uploads are limited by `MAX_UPLOAD_BYTES` (default 25 MiB per file).

## Principles

- Risk score is a heuristic review-priority signal, not a probability of guilt.
- Candidate paths are time-ordered transaction chains; they do not prove that the same funds moved.
- Ground-truth labels (`is_mule`, `scenario_id`, `scenario_type`, `role`, `is_suspicious`) are not returned by analysis endpoints.
- `directed=false` means sender/beneficiary direction is not established; clients must not draw directional arrows or enable candidate path search.
- No endpoint blocks accounts or freezes funds. Investigation cases are local records for human review.

## Health and dashboard

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service status, active dataset source and row counts |
| `GET /dashboard/summary` | Totals, risk counts, ten-bin score histogram, rule counts, alert/SAR provenance counts and notice |
| `GET /dashboard/timeseries?bucket=day\|week` | Transaction count, amount and high-risk-linked count by period |

## Accounts and reports

| Endpoint | Purpose |
|---|---|
| `GET /accounts` | Filters: `risk_level`, `search`, `flag`; sort: `risk_score`, `transaction_count`, `counterparties`, `total_inflow`, `total_outflow`, `account_id`; `order`, `page`, `page_size` (max 100) |
| `GET /accounts/{id}` | Account profile and heuristic risk indicators |
| `GET /accounts/{id}/transactions?limit=100` | Latest account transactions; `total` is the full matching count |
| `GET /accounts/{id}/network` | Focused relationship graph; supports `max_nodes`, `start`, `end`, `min_amount`, `max_amount` |
| `POST /investigations/{account_id}/report` | Deterministic account report |
| `POST /investigations/{account_id}/ask` | OpenAI-backed evidence-grounded copilot; requires backend `OPENAI_API_KEY` |
| `POST /investigations/{account_id}/report/ai` | Deterministic report plus AI analysis |
| `GET /meta/ai-status` | Whether backend AI credentials are configured and which model is selected |

## Network, transactions and paths

| Endpoint | Purpose |
|---|---|
| `GET /network/overview` | Network from high-priority seed accounts and counterparties; supports `max_nodes`, `seed_count`, date and amount filters |
| `GET /transactions` | Filters: `account_id`, `counterparty_id` (requires account_id; either direction), `source_account_id`, `destination_account_id`, `start`, `end`, `min_amount`, `max_amount`; sort by `timestamp` or `amount`; paginated response includes whole-filter `total` and `total_amount` |
| `GET /paths?source=&target=` | Candidate paths with `window_hours`, `max_hops`, `min_amount`, `max_paths`; unavailable for undirected data |

Network edges aggregate parallel transactions and include `id`, endpoints, amount, transaction count, and first/last timestamps. Use `/transactions` to inspect underlying transactions. Timestamps are UTC ISO-8601. Invalid dates return 422.

## Dataset management

| Endpoint | Purpose |
|---|---|
| `GET /datasets` | Lists built-in AMLSim, bundled synthetic demo and uploaded datasets; identifies active dataset |
| `GET /dataset/quality` | Quality report for the active dataset; `class_distribution` is always null |
| `POST /datasets/validate` | Multipart CSV validation without storing the files |
| `POST /datasets` | Validates and stores uploaded accounts/transactions CSVs; identical content yields the same ID |
| `POST /datasets/{id}/activate` | Activates a known dataset for subsequent analysis |

Uploaded files are validated and normalized before analysis. Rejected rows are reported; ground-truth labels are never included in scoring or API outputs.

## Investigations (local single-user SQLite)

| Endpoint | Purpose |
|---|---|
| `POST /investigations` | Create a case with title, description and account IDs |
| `GET /investigations` | List cases with status and pagination filters |
| `GET/PATCH/DELETE /investigations/{id}` | Read, update title/description/status, or delete a case |
| `POST/DELETE /investigations/{id}/accounts` | Add or remove accounts |
| `POST /investigations/{id}/notes` | Add analyst note |
| `POST /investigations/{id}/evidence` | Add transaction or path evidence by transaction IDs |
| `DELETE /investigations/{id}/evidence/{evidence_id}` | Remove evidence |
| `GET /investigations/{id}/evidence` | Resolve stored references to active-dataset transactions |
| `GET /investigations/{id}/brief` | Evidence-grounded case brief with limitations and human-review requirement |

Cases and uploaded datasets are local MVP storage. There is no authentication or multi-user access control.
