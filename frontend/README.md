# Frontend integration starter

The original uploaded frontend was the unmodified Next.js starter page. This directory supplies the API client/types and integration contract for the frontend developer; it is not a completed UI.

1. Merge `src/lib/api.ts` into your Next.js app.
2. Set `NEXT_PUBLIC_API_BASE_URL` to the backend origin (example `http://localhost:8000`).
3. Build the product screens described in `../docs/FRONTEND_HANDOFF.md`.
4. Do not call OpenAI from the browser. Call `api.ask(accountId, question)`.
5. Follow the E2E acceptance test before merging.
