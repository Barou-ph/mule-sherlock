from functools import lru_cache
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.services.data_loader import load_dataset
from app.services.risk_engine import build_account_features, score_accounts
from app.services.graph_engine import account_network
from app.services.investigation_engine import make_report
from app.services.ai_service import investigate, AIUnavailable

router = APIRouter(prefix="/api/v1")

@lru_cache(maxsize=1)
def _state():
    accounts, tx, source, directed = load_dataset()
    features = build_account_features(accounts, tx, directed)
    scored = score_accounts(accounts, features, directed, source)
    return accounts, tx, source, directed, scored

def _payload(row):
    return {
      "account_id": str(row["account_id"]), "customer_id": str(row.get("customer_id","")),
      "country": str(row.get("country","")), "business": str(row.get("business","")),
      "initial_balance": round(float(row.get("initial_balance",0) or 0),2),
      "risk_score": int(row["risk_score"]), "risk_level": row["risk_level"],
      "transaction_count": int(row.get("transaction_count",0)), "counterparties": int(row.get("counterparties",0)),
      "total_inflow": None if row.get("total_inflow") is None else round(float(row["total_inflow"]),2),
      "total_outflow": None if row.get("total_outflow") is None else round(float(row["total_outflow"]),2),
      "flags": list(row.get("flags") or []), "data_source": row.get("data_source"),
      "account_type": str(row.get("account_type", "")),
      "account_status": str(row.get("account_status", "")),
      "currency": str(row.get("currency", "")),
      "source_alert_count": int(row.get("source_alert_count", 0) or 0),
      "source_alert_types": list(row.get("source_alert_types") or []),
      "source_sar_flag": bool(row.get("source_sar_flag", False)),
      "source_alert_is_sar": bool(row.get("source_alert_is_sar", False)),
      "prior_sar_flag": bool(row.get("prior_sar_flag", False))
    }

def _get_account(account_id):
    *_, scored = _state()
    m = scored[scored.account_id.astype(str) == str(account_id)]
    if m.empty: raise HTTPException(404, "Account not found")
    return _payload(m.iloc[0].to_dict())

def _transactions(account_id, limit=100):
    _, tx, _, _, _ = _state()
    rows = tx[(tx.source_account.astype(str)==str(account_id)) | (tx.target_account.astype(str)==str(account_id))].head(limit)
    return rows.to_dict("records")

def _network(account_id, max_nodes=40):
    _, tx, _, directed, scored = _state()
    graph = account_network(account_id, tx, directed, max_nodes)
    scores = scored.set_index("account_id").to_dict("index")
    nodes = [{"id":str(n),"label":str(n),"risk_score":int(scores.get(str(n),{}).get("risk_score",0)),
              "risk_level":scores.get(str(n),{}).get("risk_level","UNKNOWN"),"is_focus":str(n)==str(account_id)} for n in graph.nodes]
    edges = [{"source":str(s),"target":str(t),"amount":round(float(d["amount"]),2),
              "transaction_count":int(d["count"]),"transaction_ids":d["transaction_ids"]} for s,t,d in graph.edges(data=True)]
    return {"account_id":account_id,"directed":directed,"nodes":nodes,"edges":edges,
            "note":None if directed else "Undirected relationship view: supplied sample schema does not identify sender and beneficiary."}

@router.get("/health")
def health():
    try:
        a,t,source,directed,_ = _state()
        return {"status":"ok","service":"mule-sherlock-api","version":"1.0.0","accounts":len(a),
                "transactions":len(t),"data_source":source,"transaction_direction_known":directed}
    except Exception as exc:
        raise HTTPException(503, f"Dataset unavailable: {exc}")

@router.get("/dashboard/summary")
def dashboard_summary():
    a,t,source,directed,s = _state()
    return {"total_accounts":len(s),"total_transactions":len(t),
      "high_risk_accounts":int((s.risk_level=="HIGH").sum()),"medium_risk_accounts":int((s.risk_level=="MEDIUM").sum()),
      "low_risk_accounts":int((s.risk_level=="LOW").sum()),"total_transaction_amount":round(float(t.amount.sum()),2),
      "data_source":source,"transaction_direction_known":directed,
      "accounts_with_source_alerts":int((s.get("source_alert_count", 0)>0).sum()) if "source_alert_count" in s else 0,
      "accounts_with_sar_flagged_alerts":int(s.get("source_alert_is_sar", False).sum()) if "source_alert_is_sar" in s else 0,
      "source_sar_accounts":int(s.get("source_sar_flag", False).sum()) if "source_sar_flag" in s else 0,
      "alert_transactions":int(t.get("is_alert_transaction", False).sum()) if "is_alert_transaction" in t else 0,
      "notice":"Risk scores are heuristic review-priority scores, not probabilities of guilt. Source SAR/alert labels are metadata and are excluded from risk scoring."}

@router.get("/accounts")
def list_accounts(risk_level:str|None=None,search:str|None=None,page:int=Query(1,ge=1),page_size:int=Query(25,ge=1,le=100)):
    *_,s = _state()
    r=s
    if risk_level: r=r[r.risk_level==risk_level.upper()]
    if search: r=r[r.account_id.str.contains(search,case=False,regex=False)]
    start=(page-1)*page_size
    return {"items":[_payload(x) for x in r.iloc[start:start+page_size].to_dict("records")],"total":len(r),"page":page,"page_size":page_size}

@router.get("/accounts/{account_id}")
def account_detail(account_id:str): return _get_account(account_id)

@router.get("/accounts/{account_id}/transactions")
def account_transactions(account_id:str,limit:int=Query(100,ge=1,le=500)):
    _get_account(account_id)
    rows=_transactions(account_id,limit)
    return {"account_id":account_id,"items":rows,"total":len(rows)}

@router.get("/accounts/{account_id}/network")
def account_network_route(account_id:str,max_nodes:int=Query(40,ge=2,le=100)):
    _get_account(account_id)
    return _network(account_id,max_nodes)

@router.post("/investigations/{account_id}/report")
def report(account_id:str):
    account=_get_account(account_id)
    return make_report(account,_transactions(account_id,100),_network(account_id,40))

class AskRequest(BaseModel):
    question: str = Field(min_length=5,max_length=2000)

@router.post("/investigations/{account_id}/ask")
def ask(account_id:str, body:AskRequest):
    account=_get_account(account_id)
    tx_rows=_transactions(account_id,150)
    network=_network(account_id,40)
    evidence_ids=[str(x["transaction_id"]) for x in tx_rows]
    evidence={
      "account":account,
      "transactions":tx_rows,
      "network":network,
      "transaction_ids":evidence_ids,
      "dataset_notice":"This is synthetic AMLSim data. Source SAR/alert labels are metadata, not proof of mule activity and are excluded from the risk score. Transaction direction is based on orig_acct -> bene_acct."
    }
    try:
        answer=investigate(body.question,evidence)
    except AIUnavailable as exc:
        raise HTTPException(503,detail=str(exc))
    return {"account_id":account_id,"question":body.question,"risk_score":account["risk_score"],
            "risk_level":account["risk_level"],"evidence_transaction_ids":evidence_ids,**answer}

@router.post("/investigations/{account_id}/report/ai")
def ai_report(account_id:str):
    account=_get_account(account_id)
    tx_rows=_transactions(account_id,150)
    evidence={"account":account,"transactions":tx_rows,"network":_network(account_id,40),
              "transaction_ids":[str(x["transaction_id"]) for x in tx_rows]}
    try:
        ai=investigate("Prepare a concise, evidence-grounded investigation brief for this account.",evidence)
    except AIUnavailable as exc:
        raise HTTPException(503,detail=str(exc))
    return {"account_id":account_id,"rule_based_report":make_report(account,tx_rows,_network(account_id,40)),"ai_analysis":ai}

@router.get("/meta/ai-status")
def ai_status():
    from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
    return {"configured":bool(OPENAI_API_KEY),"provider":"OpenAI" if OPENAI_API_KEY else None,
            "model":OPENAI_MODEL if OPENAI_API_KEY else None}
