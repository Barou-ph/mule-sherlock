# API contract

Base URL: backend deployment origin  
Prefix: `/api/v1`  
JSON responses unless noted.

## `GET /health`
Returns service status, account count, transaction count, data source, and `transaction_direction_known`.

## `GET /dashboard/summary`
Returns:
- `total_accounts`, `total_transactions`
- `high_risk_accounts`, `medium_risk_accounts`, `low_risk_accounts`
- `total_transaction_amount`
- `data_source`, `transaction_direction_known`
- `accounts_with_source_alerts`, `accounts_with_sar_flagged_alerts`
- `source_sar_accounts`, `alert_transactions`
- `notice` with risk-score disclaimer and label policy

## `GET /accounts`
Query parameters:
- `risk_level`: optional HIGH, MEDIUM, LOW
- `search`: optional account ID substring
- `page`: default 1
- `page_size`: default 25, max 100

Response: `{ items: Account[], total, page, page_size }`.

Account objects include account ID, customer display ID, country, account type/status, currency, heuristic score/level, transaction count, counterparties, optional directed inflow/outflow, rule flags, and source alert/SAR metadata. Names, street addresses, dates of birth, and SSN-shaped source fields are not exposed.

## `GET /accounts/{account_id}`
Returns the account object described above.

## `GET /accounts/{account_id}/transactions?limit=100`
Returns `{ account_id, items, total }`. Transaction fields include:
- `transaction_id`, `source_account`, `target_account`
- `amount`, `transaction_type`, `timestamp`
- `source_is_sar`, `source_alert_id`
- `is_alert_transaction`, `alert_types`

Source alert/SAR fields are provenance metadata, not proof of mule activity and not inputs to the heuristic risk score.

## `GET /accounts/{account_id}/network?max_nodes=40`
Returns `{ account_id, directed, nodes, edges, note }`.
- Node: `id`, `label`, `risk_score`, `risk_level`, `is_focus`.
- Edge: `source`, `target`, `amount`, `transaction_count`, `transaction_ids`.
- For the full AMLSim export, `directed=true` because `orig_acct` and `bene_acct` explicitly encode originator and beneficiary.
- For the older sample schema, `directed=false`; do not display arrows or infer money flow.

## `POST /investigations/{account_id}/report`
No request body. Returns deterministic rule-based report including findings, evidence transaction IDs, limitations, and recommended actions.

## `POST /investigations/{account_id}/ask`
Request:
```json
{ "question": "Why is this account prioritized for investigation?" }
```
Question length: 5–2,000 chars.

Response includes:
- `account_id`, `question`, `risk_score`, `risk_level`
- `answer`
- `key_findings[]`: `title`, `explanation`, `evidence_transaction_ids`, `confidence_label`
- `recommended_actions[]`, `limitations[]`
- `evidence_transaction_ids[]`, `model`, `ai_generated`

This endpoint calls OpenAI from the backend. It returns HTTP 503 if no API key is configured or provider call fails. The frontend must display this as an error/unavailable state, never fake a model response.

## `POST /investigations/{account_id}/report/ai`
Returns `rule_based_report` plus `ai_analysis`. This also requires a configured OpenAI key.

## `GET /meta/ai-status`
Returns whether the key is configured, provider name, and configured model. It does not expose the secret key.

## Common errors
- 404: account not found.
- 422: invalid query/body validation.
- 503: dataset unavailable or AI not configured/provider unavailable.

## Example cURL
```bash
curl -X POST "http://localhost:8000/api/v1/investigations/574/ask" \
  -H "Content-Type: application/json" \
  -d '{"question":"Why is this account prioritized for investigation?"}'
```
