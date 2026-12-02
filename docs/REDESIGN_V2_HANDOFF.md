# Mule Sherlock — Redesign V2 handoff

## Scope of this iteration

This iteration establishes a stronger Victorian intelligence visual system while preserving the existing application routes, API client, backend contracts, data flow, and investigation feature components.

### Implemented
- Replaced the generic sidebar with a Sherlock-branded investigation desk navigation, custom shield/magnifier monogram, numbered navigation, active-state treatment, and dossier-style dataset area.
- Added a skippable, session-scoped opening sequence with a transaction ledger, animated magnifying glass, tracing paths, warm metallic lighting, and reduced-motion handling. This is a CSS 3D composition, not a WebGL/Three.js scene.
- Reworked the global palette to walnut, leather, antique brass, parchment, cognac, and muted green, including a coordinated light theme.
- Reframed the dashboard masthead, metrics, and analytical surfaces without changing the summary API or metric calculations.
- Added responsive adjustments and reduced-motion overrides.

### Intentionally unchanged
- Backend routes and API contracts.
- API client, schemas, risk calculations, and data pipeline.
- Cytoscape network implementation and graph semantics.
- Accounts, investigations, evidence, dataset, and AI Copilot business logic.

### Not yet implemented / verification required
- A real Three.js / WebGL hero scene with camera movement and physically based materials.
- A fully redesigned graph investigation board with synchronized time scrubbing and graph snapshots.
- Persistent drag-and-drop evidence arrangement.
- Browser-based visual regression, interaction, accessibility, and responsive QA.
- Frontend production build, lint, and typecheck. Dependency installation could not complete in the current environment, so these checks must be run locally.

## Local verification

```powershell
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Run the backend tests using the existing backend instructions in `backend/README.md`.
