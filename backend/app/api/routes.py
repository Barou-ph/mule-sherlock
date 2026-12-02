import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from app.services.graph_engine import build_network, filter_transactions
from app.services.params import parse_ts
from app.services.investigation_engine import make_report
from app.services.serializers import account_payload as _account_payload, records as _records
from app.services.state import get_state as _state

router = APIRouter(prefix="/api/v1")

@router.get("/health")
def health():
    try:
        accounts, tx, source, directed, _ = _state()
        return {"status": "ok", "service": "mule-sherlock-api",
                "accounts": len(accounts), "transactions": len(tx),
                "data_source": source, "transaction_direction_known": directed}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))

@router.get("/dashboard/summary")
def dashboard_summary():
    accounts, tx, source, directed, scored = _state()
    bins = [(lo, lo + 10) for lo in range(0, 100, 10)]
    hist = [{"lower": lo, "upper": hi,
             "count": int(((scored.risk_score >= lo) & ((scored.risk_score < hi) if hi < 100 else (scored.risk_score <= hi))).sum())}
            for lo, hi in bins]
    flags = scored["flags"].explode().dropna()
    return {
        "total_accounts": int(len(scored)),
        "total_transactions": int(len(tx)),
        "high_risk_accounts": int((scored.risk_level == "HIGH").sum()),
        "medium_risk_accounts": int((scored.risk_level == "MEDIUM").sum()),
        "low_risk_accounts": int((scored.risk_level == "LOW").sum()),
        "total_transaction_amount": round(float(tx.amount.sum()), 2),
        "risk_score_histogram": hist,
        "flag_counts": {str(k): int(v) for k, v in flags.value_counts().items()},
        "data_source": source,
        "transaction_direction_known": directed,
        "notice": "Risk scores prioritize review; they are not probabilities of guilt."
    }


SORT_FIELDS = {"risk_score", "ml_score", "anomaly_percentile", "transaction_count", "counterparties", "total_inflow", "total_outflow", "account_id"}


@router.get("/accounts")
def list_accounts(
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    flag: str | None = Query(default=None, description="Only accounts with this triggered rule"),
    sort: str = Query(default="risk_score"),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100)
):
    if sort not in SORT_FIELDS:
        raise HTTPException(status_code=422, detail=f"sort must be one of {sorted(SORT_FIELDS)}")
    *_, scored = _state()
    result = scored
    if risk_level:
        result = result[result.risk_level == risk_level.upper()]
    if search:
        result = result[result.account_id.str.contains(search, case=False, regex=False)]
    if flag:
        result = result[result["flags"].map(lambda f: flag in (f or []))]
    result = result.sort_values([sort, "account_id"], ascending=[order == "asc", True], kind="stable")
    total = len(result)
    start = (page - 1) * page_size
    rows = result.iloc[start:start + page_size]
    return {"items": [_account_payload(r) for r in rows.to_dict("records")],
            "total": total, "page": page, "page_size": page_size}


@router.get("/accounts/{account_id}")
def account_detail(account_id: str):
    *_, scored = _state()
    matches = scored[scored.account_id == str(account_id)]
    if matches.empty:
        raise HTTPException(status_code=404, detail="Account not found")
    return _account_payload(matches.iloc[0].to_dict())

@router.get("/accounts/{account_id}/transactions")
def account_transactions(account_id: str, limit: int = Query(default=100, ge=1, le=500)):
    _, tx, _, _, scored = _state()
    if not (scored.account_id == str(account_id)).any():
        raise HTTPException(status_code=404, detail="Account not found")
    matching = tx[
        (tx.source_account_id.astype(str) == str(account_id)) |
        (tx.destination_account_id.astype(str) == str(account_id))
    ]
    return {"account_id": account_id, "items": _records(matching.head(limit)), "total": int(len(matching))}

@router.get("/accounts/{account_id}/network")
def account_network_route(
    account_id: str,
    max_nodes: int = Query(default=40, ge=2, le=150),
    start: str | None = None,
    end: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    transaction_type: str | None = None,
):
    _, tx, _, directed, scored = _state()
    if not (scored.account_id == str(account_id)).any():
        raise HTTPException(status_code=404, detail="Account not found")
    view = filter_transactions(tx, parse_ts(start, "start"), parse_ts(end, "end"), min_amount, max_amount, transaction_type)
    net = build_network(view, scored, directed, focus=str(account_id), max_nodes=max_nodes)
    if not any(n["id"] == str(account_id) for n in net["nodes"]):
        # Focus account has no transactions under the current filters: still show it, alone.
        row = scored[scored.account_id == str(account_id)].iloc[0]
        net["nodes"].append({"id": str(account_id), "label": str(account_id), "risk_score": int(row.risk_score),
                             "risk_level": row.risk_level, "account_type": None, "account_status": None,
                             "transaction_count": int(row.transaction_count), "flags": list(row["flags"] or []),
                             "is_focus": True, "is_seed": True})
    return {"account_id": account_id, "directed": directed, **net,
            "note": None if directed else "Undirected relationship view: source sample does not explicitly identify sender and beneficiary."}


@router.post("/investigations/{account_id}/report")
def investigation_report(account_id: str):
    *_, scored = _state()
    matches = scored[scored.account_id == str(account_id)]
    if matches.empty:
        raise HTTPException(status_code=404, detail="Account not found")
    return make_report(_account_payload(matches.iloc[0].to_dict()))
