# Mule Sherlock redesign handoff

## Direction

**MULE SHERLOCK — The Art of Financial Investigation**

- Cinematic Victorian visual language: dark walnut, leather brown, antique brass and warm parchment.
- Modern intelligence workspace: data-first layouts, legible tables and graph exploration.
- Typography: classic serif for editorial headings; system sans-serif for interface; tabular numerals for metrics.

## Implemented in this redesign pass

- Replaced the default blue/gray token palette with the walnut/brass/parchment system.
- Kept a dark default theme and retained the existing light-theme toggle.
- Added a custom Sherlock emblem (magnifier + MS mark in a shield-like seal) as a reusable SVG component.
- Reworked the sidebar into an investigation-desk navigation with the new emblem and labels.
- Added a full-screen opening sequence built from layered CSS 3D transforms, a parchment case sheet and an animated magnifying glass. It runs once per tab session, can be skipped, and is suppressed for `prefers-reduced-motion`.
- Added a daily timeline scrubber and replay control to Network Explorer. It reads the backend `/dashboard/timeseries` endpoint and changes the network's existing date query; it does not fabricate graph data.
- Added restrained hover/depth treatment to evidence cards.
- Preserved the existing frontend routes, typed API client, Cytoscape graph implementation and backend contracts.

## Deliberate implementation constraints

- The opening sequence is CSS 3D, not a Three.js/WebGL scene. This avoids introducing a new rendering dependency and keeps the intro lightweight. A true Three.js scene can be considered after profiling the deployed experience.
- Evidence cards have visual hover feedback; drag-to-reorder is not included because the current investigation API has no evidence-order persistence contract. A browser-only reorder would be lost on refresh and would misleadingly imply saved ordering.
- Existing date filters and the timeline replay are based on the backend's daily time-series. The network continues to be fetched from the existing network endpoint for each selected date range.
- No backend route, request schema, response schema, risk scoring rule or AI behavior was changed.

## Validation still required in the project environment

Run from `frontend/`:
- `npm ci`
- `npm run lint`
- `npm run typecheck`
- `npm test`
- `npm run build`

Run from `backend/`:
- `pytest -q`

Then perform the frontend acceptance journey in `docs/FRONTEND_HANDOFF.md` against the configured backend. This packaging environment did not complete `npm ci`, so the Next.js production build and browser-level visual checks have not been certified here.

## Security and packaging

The redesign source archive excludes Git history, dependency folders, build caches, Python bytecode/cache folders, environment files containing secrets, private keys and transient debug logs. `.env.example` files are retained.
