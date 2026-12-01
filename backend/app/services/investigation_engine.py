from datetime import datetime, timezone

DESCRIPTIONS = {
 "MANY_COUNTERPARTIES":"The account is connected to a relatively large number of distinct counterparties.",
 "ELEVATED_COUNTERPARTIES":"The account has an elevated number of distinct counterparties.",
 "HIGH_TRANSACTION_ACTIVITY":"The account has a high transaction count in this dataset.",
 "ELEVATED_TRANSACTION_ACTIVITY":"The account has an elevated transaction count in this dataset.",
 "HIGH_PASS_THROUGH_RATIO":"A high proportion of incoming value is followed by outgoing value in this directed dataset.",
 "HIGH_FAN_IN_AND_FAN_OUT":"The account has multiple distinct incoming and outgoing counterparties.",
 "SOURCE_SUSPICIOUS_FLAG":"The source dataset contains a suspicious indicator for this account.",
 "SOURCE_FRAUD_FLAG":"The source dataset contains a fraud indicator; this is source metadata and requires validation.",
 "NO_STRONG_RULE_SIGNAL":"No configured high-risk rule was triggered."
}
def make_report(account, tx_rows=None, network=None):
    flags = account.get("flags") or []
    findings = [{"code": f, "description": DESCRIPTIONS.get(f, f.replace("_"," ").title()),
                 "severity": "high" if f in {"MANY_COUNTERPARTIES","HIGH_PASS_THROUGH_RATIO","HIGH_FAN_IN_AND_FAN_OUT"} else "medium"}
                for f in flags]
    return {
      "account_id": account["account_id"],
      "title": f"Investigation brief — {account['account_id']}",
      "risk_score": int(account["risk_score"]), "risk_level": account["risk_level"],
      "executive_summary": f"Account {account['account_id']} has a heuristic review-priority score of {account['risk_score']}/100 ({account['risk_level']}). This is not a probability of guilt.",
      "findings": findings,
      "evidence_transaction_ids": [x.get("transaction_id") for x in (tx_rows or [])[:30]],
      "network_summary": {"nodes": len(network.get("nodes",[])), "edges": len(network.get("edges",[]))} if network else None,
      "limitations": [
        "The score prioritizes review; it is not a probability of criminal activity.",
        "Mule-like patterns do not establish intent, account rental, coercion, or account takeover.",
        "Undirected AMLSim sample links do not establish sender/beneficiary direction.",
        "Synthetic demo scenarios are not validated real-world detection results."
      ],
      "recommended_actions": [
        "Review the referenced transactions and counterparties.",
        "Verify customer context and legitimate business purpose through authorized systems.",
        "Escalate for human review only when corroborating evidence supports it."
      ],
      "generated_at": datetime.now(timezone.utc).isoformat()
    }
