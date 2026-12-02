from datetime import datetime, timezone

DESCRIPTIONS = {
    "FAN_IN": "The account received payments from many distinct senders within a short window.",
    "FAN_OUT": "The account paid many distinct recipients within a short window.",
    "MANY_COUNTERPARTIES": "The account exchanged value with many distinct counterparties.",
    "ELEVATED_COUNTERPARTIES": "The account has an elevated number of distinct counterparties.",
    "HIGH_TRANSACTION_ACTIVITY": "The account has a high transaction count in this dataset.",
    "ELEVATED_TRANSACTION_ACTIVITY": "The account has an elevated transaction count in this dataset.",
    "HIGH_PASS_THROUGH_RATIO": "A high proportion of incoming value is followed by outgoing value in this directed dataset.",
    "HIGH_FAN_IN_AND_FAN_OUT": "The account has multiple distinct incoming and outgoing counterparties.",
    "RAPID_PASS_THROUGH": "A large share of incoming value left the account again within a short delay.",
    "CIRCULAR_FLOW": "Transactions form a time-respecting cycle that returns to this account.",
    "BURST_ACTIVITY": "Many transactions occurred in a short window compared with the account's usual rate.",
    "SUSPICIOUS_CLUSTER": "The account is directly linked to other accounts flagged by pattern rules.",
    "SOURCE_SUSPICIOUS": "The source dataset marks this account with a suspicious indicator.",
    "SOURCE_FRAUD": "The source dataset contains a fraud indicator for this account.",
    "SOURCE_SUSPICIOUS_FLAG": "The source dataset contains a suspicious indicator for this account.",
    "SOURCE_FRAUD_FLAG": "The source dataset contains a fraud indicator; this is source metadata and requires validation.",
    "NO_STRONG_RULE_SIGNAL": "No configured high-risk rule was triggered.",
}


def _describe(code: str) -> str:
    return DESCRIPTIONS.get(code, code.replace("_", " ").title())


def make_report(account, tx_rows=None, network=None):
    flags = account.get("flags") or []
    score = int(account["risk_score"])
    level = account["risk_level"]
    high_codes = {"MANY_COUNTERPARTIES", "HIGH_PASS_THROUGH_RATIO", "HIGH_FAN_IN_AND_FAN_OUT", "RAPID_PASS_THROUGH", "CIRCULAR_FLOW"}
    findings = [
        {
            "code": flag,
            "description": _describe(flag),
            "severity": "info" if flag == "NO_STRONG_RULE_SIGNAL" else ("high" if flag in high_codes else "medium"),
        }
        for flag in flags
    ]
    if not findings:
        findings.append({
            "code": "NO_STRONG_RULE_SIGNAL",
            "description": _describe("NO_STRONG_RULE_SIGNAL"),
            "severity": "info",
        })
    return {
        "account_id": account["account_id"],
        "title": f"Investigation brief — {account['account_id']}",
        "risk_score": score,
        "risk_level": level,
        "executive_summary": f"Account {account['account_id']} has a rule-based review-priority score of {score}/100 ({level}). This is not a probability of guilt.",
        "findings": findings,
        "evidence_transaction_ids": [x.get("transaction_id") for x in (tx_rows or [])[:30]],
        "network_summary": {"nodes": len(network.get("nodes", [])), "edges": len(network.get("edges", []))} if network else None,
        "limitations": [
            "The score prioritizes review; it is not a probability of criminal activity.",
            "Mule-like patterns do not establish intent, account rental, coercion, or account takeover.",
            "Undirected AMLSim sample links do not establish sender/beneficiary direction.",
            "Synthetic demo scenarios are not validated real-world detection results.",
        ],
        "recommended_actions": [
            "Review the referenced transactions and counterparties.",
            "Verify customer context and legitimate business purpose through authorized systems.",
            "Escalate for human review only when corroborating evidence supports it.",
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
