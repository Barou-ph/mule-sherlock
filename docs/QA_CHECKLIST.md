# Backend and end-to-end QA checklist

## Backend smoke tests
- [ ] `GET /api/v1/health` returns 200 and nonzero account/transaction counts.
- [ ] Dashboard summary returns nonzero counts.
- [ ] Accounts pagination/filter/search work.
- [ ] Account details return 404 for unknown IDs.
- [ ] Transactions endpoint returns transaction IDs and amounts.
- [ ] Network endpoint returns nodes/edges and correct `directed` flag.
- [ ] Rule-based report contains limitations and recommendations.
- [ ] AI status correctly reports configured/not configured.
- [ ] AI ask returns a live model response when a valid key is configured.
- [ ] AI report returns both rule-based and AI analysis.
- [ ] Invalid/unknown account and malformed question are handled.
- [ ] Provider timeout / invalid key is shown as an error, not a mock answer.

## Frontend E2E
Follow `FRONTEND_HANDOFF.md` acceptance journey and record results. Do not mark AI test passed until an actual OpenAI response is received from the deployed backend.
