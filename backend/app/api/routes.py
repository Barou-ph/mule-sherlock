from fastapi import APIRouter, HTTPException, Query
from app.services.data_loader import load_dataset
from app.services.risk_engine import build_account_features, score_accounts
from app.services.graph_engine import account_network
from app.services.investigation_engine import make_report

router = APIRouter(prefix="/api/v1")

def _state():
    accounts, tx, source, directed = load_dataset()
    features = build_account_features(accounts, tx, directed)
    scored = score_accounts(accounts, features, directed, source)
    return accounts, tx, source, directed, scored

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
    return {
        "total_accounts": int(len(scored)),
        "total_transactions": int(len(tx)),
        "high_risk_accounts": int((scored.risk_level == "HIGH").sum()),
        "medium_risk_accounts": int((scored.risk_level == "MEDIUM").sum()),
        "low_risk_accounts": int((scored.risk_level == "LOW").sum()),
        "total_transaction_amount": round(float(tx.amount.sum()), 2),
        "data_source": source,
        "transaction_direction_known": directed,
        "notice": "Risk scores prioritize review; they are not probabilities of guilt."
    }

@router.get("/accounts")
def list_accounts(
    risk_level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100)
):
    *_, scored = _state()
    result = scored
    if risk_level:
        result = result[result.risk_level == risk_level.upper()]
    if search:
        result = result[result.account_id.str.contains(search, case=False, regex=False)]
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
    rows = tx[
        (tx.source_account.astype(str) == str(account_id)) |
        (tx.target_account.astype(str) == str(account_id))
    ].head(limit)
    return {"account_id": account_id, "items": rows.to_dict("records"), "total": int(len(rows))}

@router.get("/accounts/{account_id}/network")
def account_network_route(account_id: str, max_nodes: int = Query(default=40, ge=2, le=100)):
    _, tx, _, directed, scored = _state()
    if not (scored.account_id == str(account_id)).any():
        raise HTTPException(status_code=404, detail="Account not found")
    graph = account_network(account_id, tx, scored, directed, max_nodes)
    score_map = scored.set_index("account_id").to_dict("index")
    nodes = []
    for node in graph.nodes:
        data = score_map.get(str(node), {})
        nodes.append({"id": str(node), "label": str(node),
                      "risk_score": int(data.get("risk_score", 0)),
                      "risk_level": data.get("risk_level", "UNKNOWN"),
                      "is_focus": str(node) == str(account_id)})
    edges = []
    for source, target, data in graph.edges(data=True):
        edges.append({"source": str(source), "target": str(target),
                      "amount": round(float(data.get("amount", 0)), 2),
                      "transaction_count": int(data.get("count", 1))})
    return {"account_id": account_id, "directed": directed, "nodes": nodes,
            "edges": edges,
            "note": None if directed else "Undirected relationship view: source sample does not explicitly identify sender and beneficiary."}

@router.post("/investigations/{account_id}/report")
def investigation_report(account_id: str):
    *_, scored = _state()
    matches = scored[scored.account_id == str(account_id)]
    if matches.empty:
        raise HTTPException(status_code=404, detail="Account not found")
    return make_report(_account_payload(matches.iloc[0].to_dict()))

def _account_payload(row: dict) -> dict:
    return {
        "account_id": str(row["account_id"]),
        "customer_id": str(row.get("customer_id", "")),
        "country": str(row.get("country", "")),
        "business": str(row.get("business", "")),
        "initial_balance": round(float(row.get("initial_balance", 0) or 0), 2),
        "risk_score": int(row["risk_score"]),
        "risk_level": row["risk_level"],
        "transaction_count": int(row.get("transaction_count", 0)),
        "counterparties": int(row.get("counterparties", 0)),
        "total_inflow": None if row.get("total_inflow") is None else round(float(row["total_inflow"]), 2),
        "total_outflow": None if row.get("total_outflow") is None else round(float(row["total_outflow"]), 2),
        "flags": list(row.get("flags") or []),
        "data_source": row.get("data_source")
    }
