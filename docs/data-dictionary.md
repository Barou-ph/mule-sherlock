# Data dictionary

Canonical schemas are defined in `backend/app/data/schemas.py`. Raw files are never modified; the pipeline writes a separate normalized representation.

## Accounts (`accounts.csv`)

Primary key: `account_id`.

| Column | Type (normalized) | Nullable | Constraint / meaning |
|---|---|---|---|
| `account_id` | string | no | Unique, at most 64 characters. Later duplicates are rejected, first kept |
| `account_opened_at` | datetime, UTC | yes | Unparseable values become null with a warning |
| `account_type` | enum | no | `PERSONAL`, `BUSINESS` (case-insensitive on input) |
| `account_status` | enum | no | `ACTIVE`, `DORMANT`, `CLOSED` |
| `account_category` | string | yes | Free text (for example `retail`, `student`). Never carries labels |
| `country_code` | string | yes | Two letters, upper-cased. Anything else becomes null with a warning |

## Transactions (`transactions.csv`)

Primary key: `transaction_id`. Foreign keys: `source_account_id`, `destination_account_id` → `accounts.account_id`.

| Column | Type (normalized) | Nullable | Constraint / meaning |
|---|---|---|---|
| `transaction_id` | string | no | Unique. Exact duplicate rows and same-id conflicts are both rejected (first kept) |
| `timestamp` | datetime, UTC | no | Parsed from mixed formats; naive values are interpreted as UTC |
| `source_account_id` | string | no | Sender. Must reference a valid account |
| `destination_account_id` | string | no | Receiver. Must reference a valid account and differ from the source |
| `amount` | float64, 2 dp | no | Finite, greater than 0 and at most `max_amount` (default 1e10) |
| `currency` | string(3) | no | Upper-cased; must be in the configured allowed set |
| `transaction_type` | enum | no | `TRANSFER`, `WIRE`, `PAYMENT`, `CASH_IN`, `CASH_OUT` |
| `transaction_channel` | enum | yes | `MOBILE`, `WEB`, `BRANCH`, `ATM`, `API`. Invalid values become null with a warning |
| `transaction_status` | enum | no | `COMPLETED`, `PENDING`, `FAILED`, `REVERSED` |

Only `COMPLETED` transactions enter the analysis table. Others are valid but written to `transactions_excluded.csv`.

`amount` is stored as a rounded float rather than a decimal type. That is adequate for analytics on synthetic data and should be revisited before any use with real ledgers.

## Ground-truth labels (synthetic data only, evaluation only)

`labels_accounts.csv`: `account_id, is_mule, scenario_id, scenario_type, role`
`labels_transactions.csv`: `transaction_id, scenario_id, is_suspicious, scenario_type`
`scenarios.csv`: one row per scenario instance (type, members, transaction count, time span).

Benign look-alikes appear with `scenario_type` `benign_merchant` or `benign_payroll`, `is_mule = False` and role `hub`. Account labels are columns `scenario_type` = `normal`, role `none` for everyone else.

The names in `FORBIDDEN_FEATURE_COLUMNS` must never be used as model inputs or returned by analysis endpoints. A test checks that the API does not expose them.

## Pipeline outputs

Written by `python -m scripts.run_pipeline` into the chosen output directory:

| File | Content |
|---|---|
| `accounts_normalized.csv`, `transactions_normalized.csv` | Valid, typed rows (transactions sorted by time) |
| `transactions_excluded.csv` | Valid rows filtered by status, with a reason |
| `accounts_rejected.csv`, `transactions_rejected.csv` | Original raw values plus `row_number` and `rejection_reasons` |
| `validation_issues.csv` | `table, code, severity, row_number, record_id, field, message`. `row_number` is the CSV line number, header being line 1 |
| `quality_report.json` | Counts, missing values, duplicates, amount and frequency distributions, unique accounts, time coverage, class distribution, SHA-256 of inputs. Deterministic, with no wall-clock fields |

### Issue codes

Rejections: `MISSING_REQUIRED_VALUE`, `INVALID_ID_FORMAT`, `DUPLICATE_ACCOUNT_ID`, `DUPLICATE_RECORD`, `DUPLICATE_ID_CONFLICT`, `INVALID_ACCOUNT_TYPE`, `INVALID_ACCOUNT_STATUS`, `INVALID_AMOUNT_FORMAT`, `NON_POSITIVE_AMOUNT`, `AMOUNT_TOO_LARGE`, `INVALID_TIMESTAMP`, `INVALID_CURRENCY`, `INVALID_TRANSACTION_TYPE`, `INVALID_TRANSACTION_STATUS`, `UNKNOWN_SOURCE_ACCOUNT`, `UNKNOWN_DESTINATION_ACCOUNT`, `SELF_TRANSFER`.

Warnings (row kept): `INVALID_OPENED_AT`, `INVALID_COUNTRY_CODE`, `INVALID_CHANNEL`, `TRANSACTION_BEFORE_ACCOUNT_OPENED`, `UNKNOWN_COLUMN_IGNORED`.

Info: `OPTIONAL_COLUMN_ABSENT`, `STATUS_FILTERED`.

A row can carry several rejection reasons. Missing required columns raise `SchemaError` instead of producing partial output.

## AMLSim adapter (optional, unverified)

`app/data/adapters.py` maps AMLSim-style column names onto the canonical schema. No AMLSim files are in this repository, and the adapter has only been tested against small hand-written fixtures, not real AMLSim output. It fills defaults that AMLSim does not provide (account type, status, currency, transaction status) and lists each assumption. The AMLSim sample layout (`ACCOUNT_ID` + `COUNTER_PARTY_ACCOUNT_NUM`) does not identify sender and receiver, so it is flagged as undirected and directional metrics are withheld.
