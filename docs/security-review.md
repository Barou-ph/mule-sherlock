# Security review

Scope: this repository as a single-user local research tool. It is **not** hardened for multi-user or internet exposure.

| Area | Finding | Status |
|---|---|---|
| Secrets | A scan of tracked files found no keys or passwords. Only `.env.example` files are tracked and hold no secrets. The language-model key is read from the environment and is never logged or stored | OK |
| Environment configuration | All settings come from environment variables with safe defaults; the language model is off unless explicitly enabled | OK |
| Input validation | Query parameters have bounds; request bodies use pydantic models that forbid unknown fields; dataset, analysis and report ids are matched against strict patterns before use (no path traversal); detection config rejects unknown keys and negative or non-numeric values | OK |
| File upload | `.csv` only, UTF-8, non-empty, required columns, size limit (default 25 MiB, 413 beyond), content hashed for the stored name, validated by the same pipeline as other data. Files are read into memory up to the limit, so many concurrent large uploads could exhaust memory | Acceptable locally; add streaming and rate limits before sharing |
| CORS | Only the configured origins (default `http://localhost:3000`) | OK; set it explicitly in any other deployment |
| Error messages | Unhandled errors return `{"detail": "Internal server error"}` and are logged server-side; a test checks that internals are not leaked. Validation errors name fields and reasons | OK |
| Logging | Logs hold dataset ids, counts, rule names and short validation reasons. Rejected report checks and rejected language-model replies log at most a short text excerpt; prompts and API keys are never logged. Account and transaction ids can appear in those short excerpts | Review log retention if used with non-synthetic data |
| Dependencies | `pip-audit` on `requirements.txt` and `npm audit --omit=dev`: no known vulnerabilities on the day of review. Re-run regularly | OK at review time |
| Unsafe file processing | Model files are joblib pickles. Loading verifies a SHA-256 stored next to the file, which detects accidental or partial changes but **not** an attacker who can write both files. Models directory is git-ignored; load only models you trained | Documented risk |
| SQL | All queries are parameterised; the only formatted identifiers are constant table names | OK |
| HTML export | All dynamic text is escaped; test checks that a `<script>` note is neutralised; the page makes no external requests | OK |
| Language-model layer | Off by default. When on, only pseudonymised summary statements are sent (account and transaction ids replaced by aliases, no raw transactions, profile fields or analyst notes). The output is validated and discarded if it cites unknown evidence, adds numbers, or claims proof | Operator decides whether to send even that to a provider |
| Authentication and authorization | None. Anyone who can reach the API can read and change cases, upload data and read reports | **Open: do not expose to a network** |
| Audit log | None | Open |

Not reviewed: container or deployment hardening, TLS, rate limiting, supply-chain provenance beyond the audit tools, privacy law compliance.
