# Mule Sherlock frontend

Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4, Cytoscape.js and Recharts.

## Run locally (Windows PowerShell)

```powershell
cd D:\Downloads\mule-sherlock\frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

The frontend defaults to `http://127.0.0.1:8001` for the API. Set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` if the backend uses another host or port. The backend must allow the frontend origin through `CORS_ORIGINS`.

## Checks

```powershell
npm run lint
npm run typecheck
npm test
npm run build
```

## Pages

- `/`: dashboard, risk distribution, activity series and network preview.
- `/data`: dataset selection, CSV validation/upload and data-quality report.
- `/accounts`: searchable/filterable account list.
- `/accounts/[accountId]`: account profile, deterministic risk explanation, activity, network, transactions and Sherlock AI copilot.
- `/network`: network explorer, edge inspection and candidate path search.
- `/investigations`: local investigation case list.
- `/investigations/[caseId]`: case workspace, notes, accounts, evidence and report.

## API and safety

All browser requests go through `src/lib/api/client.ts` and `src/lib/api/endpoints.ts`; response bodies are validated with Zod. The browser never calls OpenAI directly. Configure `OPENAI_API_KEY` only in the backend environment. If it is absent, AI endpoints return HTTP 503 and the UI shows an unavailable state rather than fabricated output.

Risk scores are heuristic review-priority signals, not probabilities of guilt. Candidate paths are time-ordered account connections and do not prove the same funds moved. Source alert/SAR labels are metadata, not model inputs or proof. The UI is an analyst aid; it does not block accounts or make legal decisions.

## Known limitations

- Investigation cases and uploaded datasets are stored locally by the backend; this MVP has no authentication, roles, multi-user access control or managed audit log.
- The default AMLSim 10K data is synthetic. It is not real customer activity and does not establish real-world model accuracy.
- The scoring engine is an early rules-based heuristic; machine-learning scoring and advanced graph-pattern detection are not implemented.
- Network views are bounded to a limited number of nodes for usability.
