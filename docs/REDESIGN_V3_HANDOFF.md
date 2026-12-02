# Mule Sherlock Redesign V3

## What changed

- Replaced the previous intro with a full-screen layered CSS 3D scene: tilted ledger stack, metallic magnifier, glass reflections, moving scanline, floating evidence labels, traced transaction paths, lighting sweep, and cinematic exit.
- Intro now uses a new session key (`ms-intro-seen-v3`), so a browser that has already seen V2 still sees V3 once. It can be replayed from the desktop sidebar using **Replay cinematic opening**.
- `prefers-reduced-motion` now presents a static, dismissible intro rather than silently skipping the opening.
- Unified dark walnut / parchment / antique brass theme tokens across dark-mode routes, including charts and selected controls. Light theme remains available with coordinated parchment colors.
- Removed remaining blue/indigo/sky utility-color accents from the application shell in favor of the brass accent token. Semantic HIGH/MEDIUM/LOW risk colors remain distinct by design.

## Preserved

- Backend, API contracts, data schemas, database, AMLSim dataset, Cytoscape graph logic, and existing feature views were not rewritten.
- Existing API-derived values remain the source of dashboard and investigation data.

## Technical notes

- The opening is CSS 3D (perspective, layered transforms, lighting and animation), not a WebGL/Three.js scene. This avoids adding a large runtime dependency to every route.
- `npm ci --offline` could not complete in the build environment because `zod-validation-error@4.0.2` was not present in the local npm cache. Run `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, and `npm run build` in an environment with npm registry access before deployment.
