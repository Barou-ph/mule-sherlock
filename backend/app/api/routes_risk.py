"""Account risk detail, analysis runs, dataset statistics, model status and per-case candidate paths."""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.data import schemas as S
from app.graph.config import DetectionConfig
from app.graph.paths import find_candidate_paths
from app.graph.scoring import analyze
from app.ml import inference
from app.services.data_loader import DATASET_ID_RE, active_dataset_id, load_dataset_by_id
from app.services.risk_service import account_risk
from app.services.state import attach_ml, get_analysis, get_state
from app.storage import artifacts
from app.storage import investigations as cases

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")
ANALYSIS_ID_RE = r"^AN-\d{4,}$"


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: str | None = Field(default=None, max_length=64, description="Defaults to the active dataset. Other ids must be activated first.")
    config: dict[str, Any] | None = Field(default=None, description="Partial detection configuration; see docs/graph-analytics.md.")


@router.get("/accounts/{account_id}/risk")
def get_account_risk(account_id: str):
    """Explainable risk: score, category, triggered rules with metrics, supporting transactions, connections, ML scores."""
    _, tx, analysis = get_analysis()
    payload = account_risk(account_id, tx, analysis)
    if payload is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return payload


@router.get("/models/current")
def current_model():
    """Metadata and stored evaluation of the saved model, or `available: false` with the reason."""
    return inference.status()


def _summarize(a, accounts: int, transactions: int) -> dict[str, Any]:
    scored = a.scored
    flags = scored["flags"].explode().dropna()
    return {
        "accounts": accounts, "transactions": transactions, "transaction_direction_known": a.directed,
        "risk_levels": {lvl: int((scored.risk_level == lvl).sum()) for lvl in ("HIGH", "MEDIUM", "LOW")},
        "rule_counts": a.detection.count_by_rule(),
        "flag_counts": {str(k): int(v) for k, v in flags[flags != "NO_STRONG_RULE_SIGNAL"].value_counts().items()},
        "detectors_skipped": a.detection.skipped, "search_truncated": a.detection.truncated,
        "ml_available": a.ml is not None, "ml_unavailable_reason": a.ml_unavailable_reason,
    }


@router.post("/analysis", status_code=201)
async def run_analysis(body: AnalysisRequest | None = None):
    """Run the analysis on the active dataset with an optional configuration, store the result and return its id.

    Custom configurations are stored under the returned id only. The dashboard and account pages always use the default configuration.
    """
    body = body or AnalysisRequest()
    active = active_dataset_id()
    dataset_id = body.dataset_id or active
    if dataset_id is None or not DATASET_ID_RE.match(dataset_id):
        raise HTTPException(status_code=404, detail="Dataset not found")
    if dataset_id != active:
        raise HTTPException(status_code=409, detail="Only the active dataset can be analysed. Activate it first.")
    try:
        cfg = DetectionConfig.from_dict(body.config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    def work():
        accounts, tx, source, directed = load_dataset_by_id(dataset_id)
        result = analyze(accounts, tx, directed, source, cfg)
        attach_ml(result)
        rows = []
        for r in result.scored.itertuples(index=False):
            if r.risk_score > 0:
                rows.append({"account_id": str(r.account_id), "risk_score": int(r.risk_score), "risk_level": r.risk_level, "category": r.category,
                             "flags": list(r.flags), "ml_score": None if pd.isna(r.ml_score) else round(float(r.ml_score), 4)})
        return source, _summarize(result, len(accounts), len(tx)), rows

    try:
        source, summary, rows = await run_in_threadpool(work)
    except KeyError:
        raise HTTPException(status_code=404, detail="Dataset not found")
    saved = artifacts.save_analysis(dataset_id, source, cfg.to_dict(), summary, rows)
    logger.info("Stored analysis %s for dataset %s (%d scored accounts)", saved["analysis_id"], dataset_id, len(rows))
    return {**saved, "dataset_id": dataset_id, "data_source": source, "config": cfg.to_dict(), "summary": summary}


@router.get("/analysis/{analysis_id}")
def get_analysis_run(
    analysis_id: str,
    risk_level: str | None = Query(default=None, pattern="^(HIGH|MEDIUM|LOW)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
):
    """A stored analysis. `results` lists accounts with a score above zero, highest first."""
    import re
    if not re.match(ANALYSIS_ID_RE, analysis_id):
        raise HTTPException(status_code=404, detail="Analysis not found")
    row = artifacts.get_analysis_row(analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    items = sorted(row.pop("results"), key=lambda r: (-r["risk_score"], r["account_id"]))
    if risk_level:
        items = [r for r in items if r["risk_level"] == risk_level]
    begin = (page - 1) * page_size
    return {**row, "results": items[begin:begin + page_size], "total": len(items), "page": page, "page_size": page_size}


@router.get("/datasets/{dataset_id}/statistics")
def dataset_statistics(dataset_id: str):
    """Descriptive statistics of a dataset. Never includes ground-truth labels."""
    if not DATASET_ID_RE.match(dataset_id):
        raise HTTPException(status_code=404, detail="Dataset not found")
    try:
        accounts, tx, source, directed = load_dataset_by_id(dataset_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Dataset not found")
    amt = tx[S.AMOUNT]
    per_acct = pd.concat([tx[S.SOURCE], tx[S.DESTINATION]]).value_counts()
    pairs = tx.groupby([S.SOURCE, S.DESTINATION]).size()
    q = lambda p: round(float(amt.quantile(p)), 2) if len(amt) else None
    return {
        "dataset_id": dataset_id, "data_source": source, "transaction_direction_known": directed,
        "accounts": int(len(accounts)), "transactions": int(len(tx)),
        "accounts_with_activity": int(per_acct.size), "account_types": {str(k): int(v) for k, v in accounts[S.ACCOUNT_TYPE].value_counts().items()},
        "currencies": {str(k): int(v) for k, v in tx[S.CURRENCY].value_counts().items()},
        "period": {"start": None if tx.empty else tx[S.TIMESTAMP].min().isoformat(), "end": None if tx.empty else tx[S.TIMESTAMP].max().isoformat()},
        "amount": {"total": round(float(amt.sum()), 2), "min": None if amt.empty else round(float(amt.min()), 2), "median": q(0.5), "p95": q(0.95),
                   "max": None if amt.empty else round(float(amt.max()), 2)},
        "transactions_per_account": {"median": float(per_acct.median()) if len(per_acct) else 0.0, "max": int(per_acct.max()) if len(per_acct) else 0},
        "distinct_account_pairs": int(len(pairs)), "parallel_transaction_share": round(float(1 - len(pairs) / len(tx)), 4) if len(tx) else 0.0,
    }


@router.get("/investigations/{investigation_id}/paths")
def case_paths(
    investigation_id: str,
    window_hours: float = Query(default=72.0, gt=0, le=720),
    max_hops: int = Query(default=4, ge=1, le=6),
    max_paths_per_pair: int = Query(default=5, ge=1, le=20),
):
    """Candidate paths between every ordered pair of the case's accounts (at most 8 accounts)."""
    case = cases.get(investigation_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    _, tx, _, directed, scored = get_state()
    if not directed:
        raise HTTPException(status_code=422, detail="Candidate paths need transaction direction, which this dataset does not provide.")
    known = set(scored.account_id)
    accounts = [a for a in case["account_ids"] if a in known]
    if len(accounts) > 8:
        raise HTTPException(status_code=422, detail="Path search covers at most 8 case accounts; remove some or use /paths for one pair.")
    results = []
    for src in accounts:
        for dst in accounts:
            if src != dst:
                found = find_candidate_paths(tx, src, dst, window_hours=window_hours, max_hops=max_hops, max_paths=max_paths_per_pair)
                if found["paths"]:
                    results.append({"source": src, "target": dst, **found})
    return {"investigation_id": investigation_id, "accounts": accounts, "pairs_with_paths": results,
            "missing_accounts": [a for a in case["account_ids"] if a not in known],
            "notice": "Candidate paths are time-ordered chains of real transactions. They do not show that the same funds moved along them."}
