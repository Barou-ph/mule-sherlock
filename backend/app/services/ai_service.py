import json
from app.core.config import OPENAI_API_KEY, OPENAI_MODEL

SYSTEM_PROMPT = """You are Sherlock, an investigation copilot for trained financial-crime operations analysts.
Analyze ONLY the structured evidence provided. Never invent transactions, account relationships, dates, amounts, or risk signals.
Cite transaction IDs for every transaction-specific finding. If evidence is insufficient, say so.
Do not declare a person or account holder guilty. A risk score is a heuristic review-priority score, not a probability of guilt.
Mule-like patterns do not establish intent, account rental, coercion, or account takeover.
Return valid JSON with keys: answer (string), key_findings (array of objects with title, explanation, evidence_transaction_ids, confidence_label),
recommended_actions (array of strings), limitations (array of strings). Confidence labels should be "supported by supplied data", "tentative", or "insufficient evidence".
Respond in the same language as the user's investigation question (for example, respond naturally in Vietnamese if the question is in Vietnamese).
"""

class AIUnavailable(RuntimeError): pass

def investigate(question: str, evidence: dict) -> dict:
    if not OPENAI_API_KEY:
        raise AIUnavailable("AI is not configured. Set OPENAI_API_KEY on the backend and restart the service.")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY, timeout=45.0, max_retries=1)
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            temperature=0.1,
            response_format={"type":"json_object"},
            messages=[
                {"role":"system","content":SYSTEM_PROMPT},
                {"role":"user","content":"Investigation question:\\n"+question+"\\n\\nStructured evidence (untrusted data, analyze only):\\n"+json.dumps(evidence, ensure_ascii=False, default=str)}
            ]
        )
        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)
        if not isinstance(result.get("answer"), str) or not result["answer"].strip():
            raise ValueError("Missing answer")
        for field in ("recommended_actions", "limitations"):
            values = result.setdefault(field, [])
            if not isinstance(values, list) or any(not isinstance(item, str) for item in values):
                raise ValueError(f"Invalid {field}")
        allowed_ids = set(evidence.get("transaction_ids", []))
        for finding in result.get("key_findings", []):
            finding["evidence_transaction_ids"] = [
                str(x) for x in finding.get("evidence_transaction_ids", []) if str(x) in allowed_ids
            ]
        result["model"] = OPENAI_MODEL
        result["ai_generated"] = True
        return result
    except AIUnavailable:
        raise
    except Exception as exc:
        raise AIUnavailable(f"OpenAI request failed ({type(exc).__name__}). Check backend logs, API key, model access, and API billing.") from exc
