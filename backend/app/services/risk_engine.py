import pandas as pd

def build_account_features(accounts, tx, directed):
    ids = accounts.account_id.astype(str)
    f = pd.DataFrame({"account_id": ids})
    f["transaction_count"] = 0
    f["counterparties"] = 0
    f["total_inflow"] = 0.0 if directed else None
    f["total_outflow"] = 0.0 if directed else None
    f["in_degree"] = 0
    f["out_degree"] = 0
    f["activity_amount"] = 0.0
    if tx.empty:
        return f
    tx = tx.copy()
    tx["amount"] = pd.to_numeric(tx.amount, errors="coerce").fillna(0).clip(lower=0)
    if directed:
        involved = pd.concat([tx.source_account, tx.target_account]).value_counts()
        in_amount = tx.groupby("target_account").amount.sum()
        out_amount = tx.groupby("source_account").amount.sum()
        indeg = tx.groupby("target_account").source_account.nunique()
        outdeg = tx.groupby("source_account").target_account.nunique()
        f["transaction_count"] = f.account_id.map(involved).fillna(0).astype(int)
        f["counterparties"] = (f.account_id.map(indeg).fillna(0) + f.account_id.map(outdeg).fillna(0)).astype(int)
        f["total_inflow"] = f.account_id.map(in_amount).fillna(0.0)
        f["total_outflow"] = f.account_id.map(out_amount).fillna(0.0)
        f["in_degree"] = f.account_id.map(indeg).fillna(0).astype(int)
        f["out_degree"] = f.account_id.map(outdeg).fillna(0).astype(int)
        f["activity_amount"] = f.total_inflow + f.total_outflow
    else:
        counts = pd.concat([tx.source_account, tx.target_account]).value_counts()
        cp = {}
        amt = {}
        for r in tx.itertuples(index=False):
            cp.setdefault(r.source_account, set()).add(r.target_account)
            cp.setdefault(r.target_account, set()).add(r.source_account)
            amt[r.source_account] = amt.get(r.source_account, 0) + float(r.amount)
            amt[r.target_account] = amt.get(r.target_account, 0) + float(r.amount)
        f["transaction_count"] = f.account_id.map(counts).fillna(0).astype(int)
        f["counterparties"] = f.account_id.map(lambda x: len(cp.get(x, set())))
        f["activity_amount"] = f.account_id.map(amt).fillna(0.0)
    return f

def score_accounts(accounts, features, directed, source):
    result = accounts.merge(features, on="account_id", how="left")
    scores, flags = [], []
    for r in result.itertuples(index=False):
        score, reasons = 0, []
        if r.counterparties >= 8: score += 25; reasons.append("MANY_COUNTERPARTIES")
        elif r.counterparties >= 5: score += 15; reasons.append("ELEVATED_COUNTERPARTIES")
        if r.transaction_count >= 25: score += 20; reasons.append("HIGH_TRANSACTION_ACTIVITY")
        elif r.transaction_count >= 12: score += 10; reasons.append("ELEVATED_TRANSACTION_ACTIVITY")
        if directed:
            inflow, outflow = float(r.total_inflow or 0), float(r.total_outflow or 0)
            if inflow >= 1000 and outflow / max(inflow, 1) >= .85:
                score += 25; reasons.append("HIGH_PASS_THROUGH_RATIO")
            if r.in_degree >= 5 and r.out_degree >= 5:
                score += 20; reasons.append("HIGH_FAN_IN_AND_FAN_OUT")
        # Source SAR/fraud/alert labels are intentionally excluded from scoring
        # to avoid target leakage. They remain visible as provenance metadata.
        scores.append(min(100, score))
        flags.append(reasons or ["NO_STRONG_RULE_SIGNAL"])
    result["risk_score"] = scores
    result["risk_level"] = result.risk_score.map(lambda x: "HIGH" if x >= 70 else ("MEDIUM" if x >= 35 else "LOW"))
    result["flags"] = flags
    result["data_source"] = source
    return result.sort_values(["risk_score", "transaction_count"], ascending=False).reset_index(drop=True)
