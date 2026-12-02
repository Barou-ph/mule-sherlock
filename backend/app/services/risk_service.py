"""Per-account risk detail: rule evidence, supporting transactions, network connections and ML scores."""
from __future__ import annotations

from typing import Any

import pandas as pd

from app.data import schemas as S
from app.graph.scoring import RISK_NOTICE, CATEGORY_LABELS, AnalysisResult, explain, network_connections
from app.ml import inference
from app.ml.models import NOTICE as ML_NOTICE
from app.services.serializers import iso

MAX_SUPPORTING_TRANSACTIONS = 50


def transaction_records(tx: pd.DataFrame, ids: list[str]) -> list[dict[str, Any]]:
    """Resolve transaction ids to records from the loaded dataset, in time order. Unknown ids are skipped."""
    if not ids:
        return []
    rows = tx[tx[S.TRANSACTION_ID].isin(set(ids))].sort_values([S.TIMESTAMP, S.TRANSACTION_ID], kind="stable")
    return [{"transaction_id": str(r[S.TRANSACTION_ID]), "timestamp": iso(r[S.TIMESTAMP]), "source_account_id": str(r[S.SOURCE]),
             "destination_account_id": str(r[S.DESTINATION]), "amount": round(float(r[S.AMOUNT]), 2), "currency": str(r[S.CURRENCY])}
            for r in rows.to_dict("records")]


def ml_block(analysis: AnalysisResult, account_id: str, top_n: int = 5) -> dict[str, Any]:
    if analysis.ml is None or account_id not in analysis.ml.index:
        return {"available": False, "reason": analysis.ml_unavailable_reason or "No model scores for this account.", "notice": ML_NOTICE}
    bundle = inference.get_bundle()
    feats = analysis.features.set_index("account_id")
    ml = analysis.ml
    rank = int((ml["ml_score"] > ml.at[account_id, "ml_score"]).sum()) + 1
    return {
        "available": True, "model_version": bundle.version if bundle else None,
        "ml_score": round(float(ml.at[account_id, "ml_score"]), 4), "rank": rank, "ranked_accounts": int(len(ml)),
        "anomaly_score": round(float(ml.at[account_id, "anomaly_score"]), 4),
        "anomaly_percentile": round(float(ml.at[account_id, "anomaly_percentile"]), 1),
        "top_factors": bundle.explain(feats, account_id, top_n) if bundle else [],
        "factors_note": "Indicative: how unusual each important feature is for this account versus the training population. Not an exact attribution.",
        "notice": ML_NOTICE,
    }


def account_risk(account_id: str, tx: pd.DataFrame, analysis: AnalysisResult) -> dict[str, Any] | None:
    """Full explainable risk record, or None when the account is unknown."""
    score = analysis.scores.get(account_id)
    if score is None:
        return None
    flagged = {a for a, s in analysis.scores.items() if s.risk_level != "LOW" or s.rules}
    ids: list[str] = []
    for hit in score.rules:
        ids.extend(hit.transaction_ids)
    ids = list(dict.fromkeys(ids))
    return {
        "account_id": account_id, "risk_score": int(score.risk_score), "risk_level": score.risk_level,
        "category": score.category, "category_label": CATEGORY_LABELS[score.category],
        "rules": [{"code": h.code, "title": h.title, "points": h.points, "description": h.description, "metrics": h.metrics,
                   "transaction_ids": list(h.transaction_ids), "transaction_count": h.transaction_count,
                   "evidence_truncated": h.evidence_truncated, "related_accounts": list(h.related_accounts), "adjustment": h.adjustment}
                  for h in score.rules],
        "adjustments": score.adjustments,
        "supporting_transactions": transaction_records(tx, ids[:MAX_SUPPORTING_TRANSACTIONS]),
        "supporting_transactions_total": len(ids),
        "network_connections": network_connections(tx, account_id, flagged - {account_id}),
        "explanation": explain(score),
        "ml": ml_block(analysis, account_id),
        "detectors_skipped": analysis.detection.skipped,
        "notice": RISK_NOTICE,
    }
