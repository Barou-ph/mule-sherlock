from datetime import datetime, timezone

def make_report(account: dict) -> dict:
    score = int(account["risk_score"])
    level = account["risk_level"]
    flags = account.get("flags") or []
    findings = []
    for flag in flags:
        findings.append({
            "code": flag,
            "description": _describe(flag),
            "severity": "high" if flag in {"RAPID_PASS_THROUGH", "CIRCULAR_FLOW"} else "medium"
        })
    if not findings:
        findings.append({"code": "NO_STRONG_RULE_SIGNAL",
                         "description": "No configured high-risk rule was triggered.",
                         "severity": "info"})
    summary = (
        f"Account {account['account_id']} has a rule-based risk score of {score}/100 "
        f"({level}). The score reflects observed transaction-pattern indicators "
        "and should be reviewed by an investigator; it is not a probability of guilt."
    )
    return {
        "account_id": account["account_id"],
        "title": f"Investigation brief — {account['account_id']}",
        "risk_score": score,
        "risk_level": level,
        "executive_summary": summary,
        "findings": findings,
        "limitations": [
            "Risk score is a heuristic prioritization score, not a probability of criminal activity.",
            "Mule-like transaction patterns do not establish intent, account rental, or account takeover.",
            "When using the supplied AMLSim sample schema, transaction direction is not explicit; directional flow metrics are withheld.",
            "Synthetic demo data is not evidence of real-world bank detection accuracy."
        ],
        "recommended_actions": [
            "Review the underlying transactions and counterparties.",
            "Verify customer context and legitimate business purpose through authorized institutional systems.",
            "Escalate for human review only when corroborating evidence supports it."
        ],
        "generated_at": datetime.now(timezone.utc).isoformat()
    }

def _describe(code: str) -> str:
    descriptions = {
        "FAN_IN": "The account received payments from many distinct senders within a short window.",
        "FAN_OUT": "The account paid many distinct recipients within a short window.",
        "MANY_COUNTERPARTIES": "The account exchanged value with many distinct counterparties within a short window.",
        "RAPID_PASS_THROUGH": "A large share of incoming value left the account again within a short delay.",
        "CIRCULAR_FLOW": "Transactions form a time-respecting cycle that returns to this account.",
        "BURST_ACTIVITY": "Many transactions occurred in a short window compared with the account's usual rate.",
        "SUSPICIOUS_CLUSTER": "The account is directly linked to other accounts flagged by pattern rules.",
        "SOURCE_SUSPICIOUS": "The source dataset marks this account with a suspicious indicator.",
        "SOURCE_FRAUD": "The source dataset contains a fraud indicator for this account.",
        "NO_STRONG_RULE_SIGNAL": "No configured pattern rule was triggered.",
    }
    return descriptions.get(code, code.replace("_", " ").title())
