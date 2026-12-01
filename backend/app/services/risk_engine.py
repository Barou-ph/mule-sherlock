from __future__ import annotations
import pandas as pd

def build_account_features(accounts: pd.DataFrame, tx: pd.DataFrame, directed: bool) -> pd.DataFrame:
    ids = accounts["account_id"].astype(str)
    features = pd.DataFrame({"account_id": ids})
    features["transaction_count"] = 0
    features["counterparties"] = 0
    features["total_inflow"] = 0.0 if directed else None
    features["total_outflow"] = 0.0 if directed else None
    features["in_degree"] = 0
    features["out_degree"] = 0
    features["activity_amount"] = 0.0

    if tx.empty:
        return features
    tx = tx.copy()
    tx["amount"] = pd.to_numeric(tx["amount"], errors="coerce").fillna(0.0).clip(lower=0)
    all_ids = set(ids)
    tx = tx[tx.source_account_id.isin(all_ids) & tx.destination_account_id.isin(all_ids)]

    if directed:
        involved = pd.concat([tx.source_account_id, tx.destination_account_id]).value_counts()
        in_amount = tx.groupby("destination_account_id").amount.sum()
        out_amount = tx.groupby("source_account_id").amount.sum()
        indeg = tx.groupby("destination_account_id").source_account_id.nunique()
        outdeg = tx.groupby("source_account_id").destination_account_id.nunique()
        activity = tx.groupby("source_account_id").amount.sum().add(
            tx.groupby("destination_account_id").amount.sum(), fill_value=0
        )
        features["transaction_count"] = features.account_id.map(involved).fillna(0).astype(int)
        features["counterparties"] = (
            features.account_id.map(indeg).fillna(0) + features.account_id.map(outdeg).fillna(0)
        ).astype(int)
        features["total_inflow"] = features.account_id.map(in_amount).fillna(0.0)
        features["total_outflow"] = features.account_id.map(out_amount).fillna(0.0)
        features["in_degree"] = features.account_id.map(indeg).fillna(0).astype(int)
        features["out_degree"] = features.account_id.map(outdeg).fillna(0).astype(int)
        features["activity_amount"] = features.account_id.map(activity).fillna(0.0)
    else:
        involved = pd.concat([tx.source_account_id, tx.destination_account_id]).value_counts()
        counterpart_map = {}
        amount_map = {}
        for row in tx.itertuples(index=False):
            counterpart_map.setdefault(row.source_account_id, set()).add(row.destination_account_id)
            counterpart_map.setdefault(row.destination_account_id, set()).add(row.source_account_id)
            amount_map[row.source_account_id] = amount_map.get(row.source_account_id, 0.0) + row.amount
            amount_map[row.destination_account_id] = amount_map.get(row.destination_account_id, 0.0) + row.amount
        features["transaction_count"] = features.account_id.map(involved).fillna(0).astype(int)
        features["counterparties"] = features.account_id.map(
            lambda x: len(counterpart_map.get(x, set()))
        )
        features["activity_amount"] = features.account_id.map(amount_map).fillna(0.0)
    return features

def score_accounts(accounts: pd.DataFrame, features: pd.DataFrame, directed: bool, source: str) -> pd.DataFrame:
    result = accounts.merge(features, on="account_id", how="left").fillna({
        "transaction_count": 0, "counterparties": 0, "activity_amount": 0
    })
    scores, flags = [], []
    for row in result.itertuples(index=False):
        score = 0
        reasons = []
        # Conservative heuristic signals, not probability of criminality.
        if row.counterparties >= 8:
            score += 25; reasons.append("MANY_COUNTERPARTIES")
        elif row.counterparties >= 5:
            score += 15; reasons.append("ELEVATED_COUNTERPARTIES")
        if row.transaction_count >= 25:
            score += 20; reasons.append("HIGH_TRANSACTION_ACTIVITY")
        elif row.transaction_count >= 12:
            score += 10; reasons.append("ELEVATED_TRANSACTION_ACTIVITY")
        if directed:
            inflow = float(row.total_inflow or 0)
            outflow = float(row.total_outflow or 0)
            if inflow >= 1000 and outflow / max(inflow, 1) >= 0.85:
                score += 25; reasons.append("HIGH_PASS_THROUGH_RATIO")
            if row.in_degree >= 5 and row.out_degree >= 5:
                score += 20; reasons.append("HIGH_FAN_IN_AND_FAN_OUT")
        # Source flags are evidence metadata, not treated as ground truth of mule activity.
        if bool(row.source_suspicious):
            score += 10; reasons.append("SOURCE_SUSPICIOUS_FLAG")
        if bool(row.source_fraud):
            score += 10; reasons.append("SOURCE_FRAUD_FLAG")
        score = min(100, score)
        scores.append(score)
        flags.append(reasons or ["NO_STRONG_RULE_SIGNAL"])
    result["risk_score"] = scores
    result["risk_level"] = result.risk_score.map(
        lambda x: "HIGH" if x >= 70 else ("MEDIUM" if x >= 35 else "LOW")
    )
    result["flags"] = flags
    result["data_source"] = source
    return result.sort_values(["risk_score", "transaction_count"], ascending=False).reset_index(drop=True)
