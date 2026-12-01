# Mule Sherlock frontend

Next.js 16 (App Router, Cache Components), React 19, TypeScript, Tailwind CSS 4, Cytoscape.js (network graph) and Recharts (charts). The UI is in English.

## Run

```bash
cd frontend
npm ci
cp .env.example .env.local        # only needed if the API is not at http://127.0.0.1:8000
npm run dev                       # http://localhost:3000
```

The backend must be running (see the root README) and must allow the frontend origin. The default `CORS_ORIGINS` is `http://localhost:3000`; set it on the backend if you serve the UI from elsewhere.

| Variable | Where | Default | Meaning |
|---|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | frontend | `http://127.0.0.1:8000` | Backend base URL, without `/api/v1` |
| `CORS_ORIGINS` | backend | `http://localhost:3000` | Comma-separated allowed origins |

## Checks

```bash
npm run lint
npm run typecheck     # generates Next route types, then runs tsc
npm test              # vitest unit tests
npm run build
```

## Pages

| Route | Purpose |
|---|---|
| `/` | Dashboard: totals, risk score distribution, triggered-pattern counts, transactions over time with the high-risk share, top accounts, network preview |
| `/data` | Dataset list and switching, CSV upload with validation report, data quality of the active dataset |
| `/accounts` | Account table with search, risk and pattern filters, sorting, pagination (all in the URL) and multi-select to start a case |
| `/accounts/[accountId]` | Account file: information, why it was scored, indicators, activity timeline, connected accounts, local network, transactions with direction and counterparty filters |
| `/network` | Network explorer: overview or focused ego network, date, amount and risk filters, search, node and edge inspection (the transactions behind an edge), candidate path finder with highlighting |
| `/investigations` | Case list |
| `/investigations/[caseId]` | Workspace: accounts, evidence (transactions and candidate paths), notes, status, report with HTML, JSON and print export |

## Structure

```
src/app/            routes (thin; pages are static shells with Suspense around client views)
src/features/       one folder per area: dashboard, accounts, network, data, investigations
src/components/ui/  design-system primitives (Card, Table, Risk badge, States, Form, ChartCard, Popover)
src/components/network/NetworkCanvas.tsx   Cytoscape integration
src/lib/api/        the only code that talks to the backend: client.ts (fetch, errors, zod validation),
                    schemas.ts (response contracts), endpoints.ts (typed calls)
src/lib/hooks/      useApi (fetch with abort and stale-while-reload), useUrlState, useTheme
src/lib/activity.ts pure helpers for flows, indicators and connections
src/lib/report.ts   HTML report builder (escapes all text)
```

## Design rules the UI follows

* No data is invented. Every number and row comes from an API response that is validated against a zod schema; a response that breaks the contract shows an error instead of being rendered.
* Every data view has loading, error (with retry) and empty states.
* A risk score is always labelled as a review-priority signal, not proof. Risk level is shown with an icon and words as well as color; graph nodes also differ by shape.
* A candidate path is always labelled as not proof that the same funds moved.
* Direction is only shown when the dataset records it; otherwise graph edges have no arrows and path search is disabled.
* Charts have a legend, tooltips and a table view of the same numbers. Chart series colors were checked with the dataviz palette validator in light and dark mode (the light-mode orange is slightly under 3:1 contrast on white, which is why legends and table views are required).
* Light and dark themes follow the OS and can be switched. Fonts are system fonts, so nothing is fetched from third parties.
* Keyboard focus is visible, there is a skip link, tables have captions, and the graph has a text alternative (the Accounts tab and the Paths panel).

## Known limitations

* Cases and uploaded datasets are stored locally by the backend for a single user. There is no sign-in, roles or audit log.
* The scoring shown is the early rule-based MVP. Machine-learning scores, graph pattern detection and model explanations are not implemented yet.
* The graph shows at most 150 accounts at a time (the most active ones for the chosen filters); it is not meant for whole-network visualization.
* Account pages load up to 1,000 transactions per account for the timeline and connections.
* Browser tests were run manually with Playwright and axe-core; they are not part of the repository, and no automated component tests exist yet. The unit tests cover the API client, helpers and report generation.
