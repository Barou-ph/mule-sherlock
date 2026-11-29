# Mule Sherlock API Contract

Base path: `/api/v1`

- `GET /health`
- `GET /dashboard/summary`
- `GET /accounts?risk_level=HIGH&search=ACC&page=1&page_size=25`
- `GET /accounts/{account_id}`
- `GET /accounts/{account_id}/transactions?limit=100`
- `GET /accounts/{account_id}/network?max_nodes=40`
- `POST /investigations/{account_id}/report`

Risk score is a heuristic review-priority score, not a probability of guilt.
Network response includes `directed`; clients must use it to decide whether to
render arrowheads. When `directed=false`, the API explicitly warns that sender
and beneficiary are not identified by the supplied AMLSim sample schema.
