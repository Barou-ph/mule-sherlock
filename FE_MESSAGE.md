# Message to frontend teammate

Bro, backend API and AMLSim dataset integration are ready for frontend implementation. Please read `docs/FRONTEND_HANDOFF.md` and `docs/API_CONTRACT.md` first.

**Your scope:** Next.js UI, dashboard, accounts list/detail, Cytoscape network, AI assistant panel, report UI, responsive polish, and deployment.

**Backend data:** the API now serves the AMLSim synthetic export by default: 12,043 accounts and 197,905 transactions. The full export has directed `orig_acct` → `bene_acct` relationships. Alert/SAR fields are exposed as metadata, not used by the risk score and not proof of mule activity.

**Must not skip AI:** `POST /api/v1/investigations/{account_id}/ask` is the backend OpenAI endpoint. It only performs live inference when we configure `OPENAI_API_KEY` on the backend. Your frontend sends `{ "question": "..." }` and renders the structured answer/findings/evidence/recommendations. Do not hardcode an AI answer, call OpenAI from the browser, or replace HTTP 503 with fake content.

**Use these endpoints:**
- `GET /api/v1/health`
- `GET /api/v1/dashboard/summary`
- `GET /api/v1/accounts`
- `GET /api/v1/accounts/{id}`
- `GET /api/v1/accounts/{id}/transactions`
- `GET /api/v1/accounts/{id}/network`
- `POST /api/v1/investigations/{id}/ask`
- `POST /api/v1/investigations/{id}/report`
- `POST /api/v1/investigations/{id}/report/ai`
- `GET /api/v1/meta/ai-status`

There is a typed starter client at `frontend/src/lib/api.ts`. Set `NEXT_PUBLIC_API_BASE_URL` to the deployed backend origin.

**Non-negotiable:**
- Never put `OPENAI_API_KEY` in frontend code or `NEXT_PUBLIC_*`.
- Never hardcode data or AI findings.
- Respect `directed` in network rendering.
- Display the synthetic-data and heuristic-risk disclaimers.
- Do not expose synthetic SSN/address/date-of-birth fields.
- Show loading, empty, error, and AI-unavailable states.

**Required E2E:** dashboard → open an API-returned account → transactions/network → ask AI → verify evidence IDs → rule report + AI report → nonexistent account → AI-unconfigured state → incognito/device test.

Send backend URL, frontend URL, screenshots, and a pass/fail list for each E2E step before calling FE done.
