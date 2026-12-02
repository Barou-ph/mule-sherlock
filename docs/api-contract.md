# Mule Sherlock API contract

Base path: `/api/v1`. Interactive docs at `/docs` (OpenAPI). Errors use FastAPI's `{"detail": ...}` body with 404 (unknown id), 413 (upload too large) or 422 (invalid input).

Principles the API keeps:

- A risk score is a heuristic review-priority signal, **not** a probability of guilt.
- A candidate path is a sequence of real transactions that fit a time window. It does **not** show that the same funds moved through it. Every `/paths` response carries a `notice` saying so.
- Ground-truth labels (`is_mule`, `scenario_id`, `scenario_type`, `role`, and similar) are never returned by any endpoint. A test enforces this.
- `directed=false` means the dataset does not say who sent and who received (the AMLSim sample). Clients must not draw arrowheads then.
- Nothing here blocks accounts or freezes funds. Cases and notes are local records for human analysts.

## Health and dashboard

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness and active data source |
| `GET /dashboard/summary` | Totals, risk-level counts, `risk_score_histogram` (10 bins of `{lower, upper, count}`), `flag_counts` (accounts per triggered rule), `total_transaction_amount`, `transaction_direction_known`, `notice`. For a top-risk list use `GET /accounts?sort=risk_score` |
| `GET /dashboard/timeseries?bucket=day\|week` | Per-period `transaction_count`, `high_risk_transaction_count`, `total_amount`. Counts sum to the dataset total |

## Datasets and data quality

| Endpoint | Purpose |
|---|---|
| `GET /datasets` | `{active, items[{id, name, kind, active, ...}]}`. Ids: `demo`, `amlsim`, `ds_<12 hex>` |
| `GET /dataset/quality` | Quality report of the active dataset plus `dataset{id, name, kind, direction_known, adapter_assumptions}`. `class_distribution` is always `null` |
| `POST /datasets/validate` | Multipart `accounts` + `transactions` CSV files. Validates and reports, stores nothing |
| `POST /datasets` | Same files plus optional form field `name`. Stores the files, returns 201 and `dataset`. Identical content gives the identical id |
| `POST /datasets/{id}/activate` | Makes the dataset the active one. All later analysis uses it. Unknown id gives 404 |

Upload limits: `.csv` only, UTF-8, non-empty, required columns present, at most `MULE_MAX_UPLOAD_BYTES` per file (default 25 MiB; 413 beyond that). Files are validated by the same pipeline as every other source. Invalid rows are rejected with a reason and reported, never silently dropped.

## Accounts

| Endpoint | Query parameters |
|---|---|
| `GET /accounts` | `risk_level`, `search`, `flag` (triggered rule), `sort` (`risk_score`, `transaction_count`, `total_inflow`, `total_outflow`, `counterparties`, `account_id`), `order`, `page`, `page_size` (max 100) |
| `GET /accounts/{id}` | One account with its score and `flags` |
| `GET /accounts/{id}/transactions` | `limit` (max 500) |
| `GET /accounts/{id}/network` | `max_nodes`, `start`, `end`, `min_amount`, `max_amount`. Focus account plus its most active counterparties |
| `GET /accounts/{id}/risk` | Explainable risk: `risk_score`, `risk_level`, `category`, `rules[]` (code, title, points, description, metrics, `transaction_ids`, `related_accounts`), `adjustments`, `supporting_transactions`, `network_connections`, `explanation`, `ml` (`available`, rank, scores, `top_factors`), `detectors_skipped`, `notice` |
| `POST /investigations/{id}/report` | Legacy deterministic single-account report |

Account objects also carry `category`, `ml_score` and `anomaly_percentile` (both `null` without a model), and `total_inflow`/`total_outflow` are `null` when direction is unknown. `flag` and `sort` accept the rule codes `FAN_IN`, `FAN_OUT`, `MANY_COUNTERPARTIES`, `RAPID_PASS_THROUGH`, `CIRCULAR_FLOW`, `BURST_ACTIVITY`, `SUSPICIOUS_CLUSTER`; `sort` also accepts `ml_score` and `anomaly_percentile`.

## Analysis, models, statistics, reports

| Endpoint | Purpose |
|---|---|
| `POST /analysis` | Body `{dataset_id?, config?}`. Runs the analysis on the active dataset (other ids give 409), stores it, returns 201 with `analysis_id` (`AN-0001`), `config`, `summary`. A partial `config` (see graph-analytics.md) is validated: unknown or negative values give 422. Custom configurations apply to this stored result only |
| `GET /analysis/{id}` | Stored run. `risk_level`, `page`, `page_size` (max 200) page the `results` (accounts with a score above zero) |
| `GET /datasets/{id}/statistics` | Counts, period, amount distribution, currencies, account types, pair statistics. No labels |
| `GET /models/current` | `available`, version, training description, stored metrics and notice, or `available: false` with the reason |
| `GET /investigations/{id}/paths` | Candidate paths between the case's accounts (at most 8). `window_hours`, `max_hops`, `max_paths_per_pair` |
| `POST /reports` | Body `{account_id, investigation_id?, use_language_model?}`. 201 with the stored report (13 sections, evidence list, `human_review_required`). Unknown account or case gives 404 |
| `GET /reports/{id}`, `GET /reports` | `format=json` (default) or `html`; the list takes `account_id`, `limit` |

Unhandled errors return `500 {"detail": "Internal server error"}`.

## Network and transactions

| Endpoint | Purpose |
|---|---|
| `GET /network/overview` | Highest-scored accounts plus their counterparties. Parameters: `max_nodes`, `seed_count`, `start`, `end`, `min_amount`, `max_amount` |
| `GET /transactions` | Filter by `account_id`, `counterparty_id` (needs `account_id`; both directions), `source_account_id`, `destination_account_id`, `start`, `end`, `min_amount`, `max_amount`; `sort` (`timestamp` or `amount`), `order`, `page`, `page_size` (max 200). Returns `total` and `total_amount` for the whole filter |
| `GET /paths?source=&target=` | Candidate transaction paths. `window_hours` (default 72), `max_hops` (1 to 6, default 4), `min_amount`, `max_paths` |

Network responses: `{nodes, edges, directed, truncated, total_candidates, note}`, plus `filtered_transaction_count` on the overview and `account_id` on the per-account view. Parallel transfers between a pair are one edge with `transaction_count`, `amount`, `first_timestamp`, `last_timestamp`. The edge's underlying transactions come from `GET /transactions` with its two endpoints. Timestamps are ISO 8601 UTC; `start` and `end` without a zone are read as UTC; an unparseable value gives 422.

Paths: hops are real transactions, each starting at the previous hop's receiver and not earlier than the previous hop. Accounts are not revisited, the whole path fits `window_hours`, and the search stops at `max_expansions`, then `truncated` is `true`. The result is deterministic.

## Investigations (single-user local cases, SQLite at `MULE_DB_PATH`)

| Endpoint | Purpose |
|---|---|
| `POST /investigations` | `{title, description?, account_ids[]}`. Ids look like `INV-0001`. Unknown accounts give 404 |
| `GET /investigations` | `status`, `page`, `page_size`. Newest first |
| `GET/PATCH/DELETE /investigations/{id}` | `status` is `open`, `in_review` or `closed` |
| `POST /investigations/{id}/accounts`, `DELETE .../accounts/{account_id}` | Manage selected accounts |
| `POST /investigations/{id}/notes` | `{body}`; blank bodies give 422 |
| `POST /investigations/{id}/evidence` | `{kind: "transaction" \| "path", transaction_ids[], note?}`. A `transaction` item holds exactly one id. Transaction ids must exist. Evidence ids (`INV-0001-EV001`) are never reused |
| `DELETE /investigations/{id}/evidence/{evidence_id}` | Remove one item |
| `GET /investigations/{id}/evidence` | Evidence with its transactions resolved from the active dataset and `missing_transaction_ids` |
| `GET /investigations/{id}/brief` | Evidence-grounded case brief. Always has `human_review_required: true`, `limitations`, and `dataset_matches_case` |

Cases and uploads are meant for a single local user. There is no authentication or multi-user access control.
