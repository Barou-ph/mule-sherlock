# Reports

Code: `backend/app/reports/`. API: `POST /api/v1/reports`, `GET /api/v1/reports/{id}?format=json|html`, `GET /api/v1/reports`.

## Evidence

Every report starts from evidence items with stable ids: `EV-PROFILE`, `EV-TIME`, `EV-RULE-<CODE>`, `EV-TX-<transaction id>`, `EV-ML`, `EV-NET-<n>`, `EV-PATH-<n>`, `EV-CASE-NOTE-<n>`. Items are built from the loaded dataset and the analysis, never by a language model. Ids are the same for the same dataset and analysis.

## Structure

13 sections: identification, analysis timestamp, account, risk score and category, summary of indicators, triggered rules, supporting transactions, network relationships, candidate paths, model explanations, evidence references, limitations and uncertainty, human analyst assessment. Each statement has a kind (`fact`, `interpretation`, `metadata`, `limitation`, `absence`, `pending`). Facts and interpretations must cite evidence ids; `validate_report` checks this and the report is refused (500, logged) if it fails. `human_review_required` is always true.

## Language-model narrative (optional, off by default)

Set `MULE_LLM_ENABLED=true`, `MULE_LLM_BASE_URL`, `MULE_LLM_MODEL` (and `MULE_LLM_API_KEY` in your shell) and request `use_language_model: true`. The layer is provider-independent (`LLMProvider` protocol); the bundled `OpenAICompatibleProvider` targets chat-completions style endpoints and was only tested against a local stub, not a live service.

- Only statements already in the report are sent, with account and transaction ids replaced by aliases. No raw transactions, profile fields or analyst notes leave the process.
- The reply must cite evidence ids, may use only numbers already in the input, and may not claim proof or recommend blocking or freezing. Any violation discards the reply; the deterministic template summary is used and the reason is stored in `narrative.llm`.
- Sending even pseudonymised statements to an external provider is your decision. Use synthetic or authorized, anonymized data only.

## Limits

No PDF export (print the HTML page). The template summary is short by design. Analyst assessment fields are not editable through the API yet.
