# Frontend handoff — read before coding

## Mission

Build the Mule Sherlock UI on top of the backend API. The backend owns data, risk scoring, graph construction, AI calls, and report generation. The frontend is a presentation/client layer; do not recreate backend rules in React.

## Dataset currently served

The backend now loads `data/amlsim_10k/` by default:
- 12,043 accounts
- 197,905 transactions
- 742 accounts with source alerts
- 737 rows in `sar_accounts.csv`
- 671 alert-linked transactions
- `orig_acct` → `bene_acct` is a directed transaction relationship

The small 250-account synthetic demo dataset is fallback only. Show the synthetic-data notice. Source SAR/alert labels are metadata and are excluded from the risk score.

## Required screens

1. **Case Board / Dashboard**
   - `GET /api/v1/dashboard/summary`
   - `GET /api/v1/accounts?page=1&page_size=25`
   - Show totals and risk distribution. Label the risk score as a review-priority heuristic.
2. **Suspect Accounts**
   - Filter with `risk_level=HIGH|MEDIUM|LOW`, search by account ID, pagination.
   - `GET /api/v1/accounts/{account_id}`
3. **Account Investigation**
   - Account details and source alert/SAR metadata.
   - `GET /api/v1/accounts/{account_id}/transactions`
4. **Money Trail / Network**
   - `GET /api/v1/accounts/{account_id}/network`
   - Render `nodes` and `edges` with Cytoscape.
   - Respect `directed`; the full AMLSim dataset is directed. If the older sample dataset is selected, render an undirected relationship graph.
   - Edge `transaction_ids` allow click-through evidence.
5. **Sherlock's Deduction (AI)**
   - AI chat input calls `POST /api/v1/investigations/{account_id}/ask`.
   - This is a real backend OpenAI call only when `OPENAI_API_KEY` is configured and a live request succeeds.
   - Do not generate responses in the browser, hardcode sample answers, or call OpenAI directly from the frontend.
   - Show answer, key findings, evidence transaction IDs, recommended actions, and limitations.
   - On HTTP 503 show a clear AI unavailable/configuration state. Do not replace it with a fake answer.
6. **Case Report**
   - Rule-based evidence brief: `POST /api/v1/investigations/{account_id}/report`
   - AI-enhanced report: `POST /api/v1/investigations/{account_id}/report/ai`
   - Visually distinguish deterministic rule findings from LLM-generated analysis.

## Non-negotiable integration requirements

- Set `NEXT_PUBLIC_API_BASE_URL` to the deployed backend URL (no trailing slash).
- Use the typed API client in `frontend/src/lib/api.ts` or preserve the same request/response contract.
- Never put `OPENAI_API_KEY` or other server secrets in `NEXT_PUBLIC_*`.
- Never hardcode risk scores, account lists, graph edges, or AI findings.
- Do not treat SAR/alert labels as verified mule-account ground truth.
- Do not assume all networks are directed. Always inspect `directed`.
- Show loading, empty, and error states.
- Show a visible notice: AMLSim data is synthetic; risk score is a heuristic, not guilt probability.
- Do not display source identity-like columns such as SSN, street address, or date of birth.
- AI output is advisory. Do not offer automatic account blocking/freezing.

## Required frontend acceptance test

Before merge, run this end-to-end journey against the deployed backend:

1. Open dashboard; summary and account list load from API. Verify 12,043 accounts and 197,905 transactions.
2. Open one account returned by the API (the first high-scoring account is not a guaranteed mule account).
3. Load its transactions and network. Confirm graph node/edge counts match API response and direction arrows reflect `directed=true`.
4. Ask: `Why is this account prioritized for investigation? Cite the transaction IDs supporting your findings.`
5. Confirm the answer came from `/ask`, and all cited transaction IDs exist in the API evidence.
6. Generate both deterministic report and AI report; label sources separately.
7. Test a nonexistent account; UI should show not found without crashing.
8. Test with AI unconfigured; UI must show unavailable state.
9. Test on a different browser/device or incognito window, not just localhost.

Record backend URL, frontend URL, test date, and pass/fail for each step in the team's final QA notes.

## Handoff message

The frontend developer owns the UI only. The backend API is the source of truth. Build the screens and interactions against `docs/API_CONTRACT.md`, not mock data. The AI feature is exposed by the backend endpoint; call it and render its structured response. Do not remove or bypass the AI feature. When UI is complete, execute the E2E acceptance test above and report failing endpoints or response shapes before changing the contract.
