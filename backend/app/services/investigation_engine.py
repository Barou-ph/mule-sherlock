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
            "severity": "high" if flag in {
                "HIGH_PASS_THROUGH_RATIO", "HIGH_FAN_IN_AND_FAN_OUT",
                "MANY_COUNTERPARTIES"
            } else "medium"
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
        "MANY_COUNTERPARTIES": "The account interacts with a comparatively large number of distinct counterparties.",
        "ELEVATED_COUNTERPARTIES": "The account interacts with an elevated number of distinct counterparties.",
        "HIGH_TRANSACTION_ACTIVITY": "The account has a high transaction count in the available dataset.",
        "ELEVATED_TRANSACTION_ACTIVITY": "The account has an elevated transaction count in the available dataset.",
        "HIGH_PASS_THROUGH_RATIO": "A high proportion of incoming value is followed by outgoing value in the directed dataset.",
        "HIGH_FAN_IN_AND_FAN_OUT": "The account has many distinct incoming and outgoing counterparties.",
        "SOURCE_SUSPICIOUS_FLAG": "The source dataset marks this account with a suspicious indicator.",
        "SOURCE_FRAUD_FLAG": "The source dataset contains a fraud indicator for this account.",
        "NO_STRONG_RULE_SIGNAL": "No configured high-risk rule was triggered."
    }
    return descriptions.get(code, code.replace("_", " ").title())
