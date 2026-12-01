# AI implementation and safety notes

## Runtime flow

1. Frontend sends a natural-language question to the FastAPI `/ask` endpoint.
2. Backend loads account risk features, related transactions, and one-hop graph.
3. Backend serializes only this structured evidence into the OpenAI request.
4. Model returns JSON: answer, key findings, transaction references, recommended actions, limitations.
5. Backend filters each finding's evidence IDs against the IDs actually supplied.
6. Frontend renders the response with links/highlights to the corresponding transaction rows.

## Configuration

- `OPENAI_API_KEY`: secret stored only in backend environment.
- `OPENAI_MODEL`: defaults to `gpt-4o-mini`.
- API usage is billed separately by OpenAI; a ChatGPT subscription does not automatically include API credit.

## Guardrails

- Model is instructed not to invent transactions or evidence.
- Model must cite supplied transaction IDs for transaction-specific findings.
- Unsupported evidence references are removed server-side.
- Model is not allowed to label account holders guilty.
- Risk score is not a probability.
- Recommendations are investigative steps, not enforcement actions.
- Human review is mandatory.

## Known limitation

Evidence-ID filtering prevents citations to IDs outside the evidence bundle, but does not mathematically prove that every narrative statement is correct. The investigator must inspect the underlying records. Before competition submission, run adversarial prompts and confirm the model says when evidence is insufficient.
