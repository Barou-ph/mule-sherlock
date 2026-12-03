from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.services.state import get_analysis, get_state
from app.services.serializers import account_payload
from app.services.graph_engine import build_network, filter_transactions
from app.services.params import parse_ts
from app.services.investigation_engine import make_report
from app.services.ai_service import investigate, AIUnavailable
from app.services.chat_answers import answer_from_data
from app.services.chat_queries import query_chat

router = APIRouter(prefix="/api/v1")

def _state():
    return get_state()

def _payload(row):
    payload = account_payload(row)
    # Preserve a few legacy descriptive fields for the investigation copilot.
    payload.update({
        "country": str(row.get("country", "")),
        "business": str(row.get("business", "")),
        "initial_balance": round(float(row.get("initial_balance", 0) or 0), 2),
        "currency": str(row.get("currency", "")),
        "source_alert_count": int(row.get("source_alert_count", 0) or 0),
        "source_alert_types": list(row.get("source_alert_types") or []),
        "source_sar_flag": bool(row.get("source_sar_flag", False)),
        "source_alert_is_sar": bool(row.get("source_alert_is_sar", False)),
        "prior_sar_flag": bool(row.get("prior_sar_flag", False)),
    })
    return payload

def _get_account(account_id):
    *_, scored = _state()
    m = scored[scored.account_id.astype(str) == str(account_id)]
    if m.empty: raise HTTPException(404, "Account not found")
    return _payload(m.iloc[0].to_dict())

def _transactions(account_id, limit=100):
    _, tx, _, _, _ = _state()
    rows = tx[(tx.source_account.astype(str)==str(account_id)) | (tx.target_account.astype(str)==str(account_id))]
    return rows.head(limit).to_dict("records")

def _transaction_count(account_id):
    _, tx, _, _, _ = _state()
    return int(((tx.source_account.astype(str)==str(account_id)) | (tx.target_account.astype(str)==str(account_id))).sum())

def _ai_safe_transactions(rows):
    """Strip source alert/SAR metadata before sending evidence to the LLM."""
    safe = []
    for row in rows:
        safe.append({
            "transaction_id": str(row.get("transaction_id", "")),
            "timestamp": str(row.get("timestamp", "")),
            "source_account_id": str(row.get("source_account_id", row.get("source_account", ""))),
            "destination_account_id": str(row.get("destination_account_id", row.get("target_account", ""))),
            "amount": float(row.get("amount", 0) or 0),
            "currency": str(row.get("currency", "USD") or "USD"),
            "transaction_type": str(row.get("transaction_type", "TRANSFER") or "TRANSFER"),
        })
    return safe


def _ai_safe_account(account):
    return {k: v for k, v in account.items()
            if not k.startswith("source_") and k not in {"prior_sar_flag", "source_suspicious", "source_fraud"}}

def _network(account_id, max_nodes=40, start=None, end=None, min_amount=None, max_amount=None):
    _, tx, _, directed, scored = _state()
    view = filter_transactions(tx, parse_ts(start, "start"), parse_ts(end, "end"), min_amount, max_amount)
    network = build_network(view, scored, directed, focus=str(account_id), max_nodes=max_nodes)
    if view.empty:
        match = scored[scored.account_id.astype(str) == str(account_id)]
        if not match.empty:
            row = match.iloc[0].to_dict()
            network["nodes"] = [{"id": str(account_id), "label": str(account_id),
                "risk_score": int(row.get("risk_score", 0)), "risk_level": row.get("risk_level", "LOW"),
                "account_type": str(row.get("account_type") or "UNKNOWN"),
                "account_status": str(row.get("account_status") or "UNKNOWN"),
                "transaction_count": int(row.get("transaction_count", 0)), "flags": list(row.get("flags") or []),
                "is_focus": True, "is_seed": False}]
    return {"account_id": str(account_id), "directed": directed, **network,
            "filtered_transaction_count": int(len(view)),
            "note": None if directed else "Undirected relationship view: supplied sample schema does not identify sender and beneficiary."}

@router.get("/health")
def health():
    try:
        from app.core.config import APP_VERSION
        a,t,source,directed,_ = _state()
        return {"status":"ok","service":"mule-sherlock-api","version":APP_VERSION,"accounts":len(a),
                "transactions":len(t),"data_source":source,"transaction_direction_known":directed}
    except Exception as exc:
        raise HTTPException(503, f"Dataset unavailable: {exc}")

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
        "accounts_with_source_alerts": int((scored.get("source_alert_count", 0) > 0).sum()) if "source_alert_count" in scored else 0,
        "accounts_with_sar_flagged_alerts": int(scored.get("source_alert_is_sar", False).sum()) if "source_alert_is_sar" in scored else 0,
        "source_sar_accounts": int(scored.get("source_sar_flag", False).sum()) if "source_sar_flag" in scored else 0,
        "alert_transactions": int(tx.get("is_alert_transaction", False).sum()) if "is_alert_transaction" in tx else 0,
        "notice": "Risk scores are heuristic review-priority scores, not probabilities of guilt. Source SAR/alert labels are metadata and are excluded from risk scoring.",
    }


SORT_FIELDS = {"risk_score", "ml_score", "anomaly_percentile", "transaction_count", "counterparties", "total_inflow", "total_outflow", "account_id"}


@router.get("/accounts")
def list_accounts(risk_level:str|None=None,search:str|None=None,flag:str|None=None,
                 sort:str="risk_score",order:str="desc",page:int=Query(1,ge=1),page_size:int=Query(25,ge=1,le=100)):
    *_,s = _state()
    if sort not in SORT_FIELDS or order not in {"asc", "desc"}:
        raise HTTPException(422, f"sort must be one of {sorted(SORT_FIELDS)}")
    r=s.copy()
    if risk_level: r=r[r.risk_level==risk_level.upper()]
    if search: r=r[r.account_id.astype(str).str.contains(search,case=False,regex=False)]
    if flag: r=r[r["flags"].apply(lambda values: flag in (values or []))]
    r=r.sort_values([sort, "account_id"], ascending=[order=="asc", True], kind="stable", na_position="last")
    start=(page-1)*page_size
    return {"items":[_payload(x) for x in r.iloc[start:start+page_size].to_dict("records")],"total":len(r),"page":page,"page_size":page_size}

@router.get("/accounts/{account_id}")
def account_detail(account_id:str): return _get_account(account_id)

@router.get("/accounts/{account_id}/transactions")
def account_transactions(account_id:str,limit:int=Query(100,ge=1,le=500)):
    _get_account(account_id)
    rows=_transactions(account_id,limit)
    items=[]
    for row in rows:
        items.append({"transaction_id":str(row.get("transaction_id", "")),
          "timestamp":str(row.get("timestamp", "")), "source_account_id":str(row.get("source_account", "")),
          "destination_account_id":str(row.get("target_account", "")), "amount":float(row.get("amount", 0) or 0),
          "currency":str(row.get("currency", "USD")), "transaction_type":str(row.get("transaction_type", "TRANSFER")),
          "transaction_channel":row.get("transaction_channel"), "transaction_status":str(row.get("transaction_status", "COMPLETED"))})
    return {"account_id":account_id,"items":items,"total":_transaction_count(account_id)}

@router.get("/accounts/{account_id}/network")
def account_network_route(account_id:str,max_nodes:int=Query(40,ge=2,le=100),start:str|None=None,end:str|None=None,min_amount:float|None=Query(None,ge=0),max_amount:float|None=Query(None,ge=0)):
    _get_account(account_id)
    return _network(account_id,max_nodes,start,end,min_amount,max_amount)

@router.post("/investigations/{account_id}/report")
def report(account_id:str):
    account=_get_account(account_id)
    return make_report(account,_transactions(account_id,100),_network(account_id,40))

class AskRequest(BaseModel):
    question: str = Field(min_length=5,max_length=2000)
    language: Literal["vi", "en"] | None = None


def _answer_chat(body: AskRequest, evidence: dict):
    try:
        return investigate(body.question, evidence)
    except AIUnavailable:
        return answer_from_data(body.question, evidence, body.language)

def _query_investigation(body: AskRequest, account_id: str | None = None):
    if not body.question.strip():
        raise HTTPException(422, "Enter an investigation question.")
    _, tx, analysis = get_analysis()
    if account_id is not None and account_id not in analysis.scores:
        raise HTTPException(404, "Account not found")
    result = query_chat(body.question, body.language, account_id, tx, analysis)
    if result is None:
        return None
    ids = [row["transaction_id"] for row in result["transactions"]]
    accounts = result["account_ids"]
    score = analysis.scores.get(account_id or (accounts[0] if accounts else ""))
    draft = {"data_source": analysis.source, "account_ids": accounts, "transactions": result["transactions"], "paths": result["paths"]}
    response = {
        "answer": result["answer"], "key_findings": [], "recommended_actions": [],
        "limitations": result["limitations"], "model": "dataset", "ai_generated": False,
        "account_id": account_id or "SYSTEM", "question": body.question,
        "risk_score": int(score.risk_score) if score else 0,
        "risk_level": score.risk_level if score else "LOW",
        "evidence_transaction_ids": ids, "query_result": draft,
        "ranking_model_version": result.get("ranking_model_version"),
    }
    if accounts:
        evidence = {**draft, "query_answer": result["answer"], "limitations": result["limitations"], "transaction_ids": ids}
        try:
            ai = investigate(body.question, evidence)
        except AIUnavailable:
            pass
        else:
            response.update(model=ai["model"], ai_generated=True,
                            interpretation=ai["answer"], recommended_actions=ai.get("recommended_actions", []))
    return response


@router.post("/investigations/{account_id}/ask")
def ask(account_id:str, body:AskRequest):
    result = _query_investigation(body, account_id)
    if result is not None:
        return result
    account=_get_account(account_id)
    tx_rows=_transactions(account_id,150)
    network=_network(account_id,40)
    evidence_ids=[str(x["transaction_id"]) for x in tx_rows]
    safe_tx_rows = _ai_safe_transactions(tx_rows)
    _, _, data_source, directed, _ = _state()
    if data_source.startswith("ibm_amlsim") or data_source == "mule_sherlock_synthetic_demo":
        dataset_notice = "This dataset is synthetic demonstration data, not real bank activity. Source SAR/alert labels are metadata, not proof of mule activity and are excluded from the risk score."
    else:
        dataset_notice = "This is a user-uploaded dataset. Its provenance and authorization must be verified by the analyst; source labels are not proof of mule activity."
    evidence={
      "account":_ai_safe_account(account),
      "transactions":safe_tx_rows,
      "network":network,
      "transaction_ids":evidence_ids,
      "dataset_notice":dataset_notice,
      "transaction_direction_known":directed,
    }
    answer = _answer_chat(body, evidence)
    return {"account_id":account_id,"question":body.question,"risk_score":account["risk_score"],
            "risk_level":account["risk_level"],"evidence_transaction_ids":evidence_ids,**answer}

@router.post("/investigations/{account_id}/report/ai")
def ai_report(account_id:str):
    account=_get_account(account_id)
    tx_rows=_transactions(account_id,150)
    safe_tx_rows = _ai_safe_transactions(tx_rows)
    evidence={"account":_ai_safe_account(account),"transactions":safe_tx_rows,"network":_network(account_id,40),
              "transaction_ids":[str(x["transaction_id"]) for x in safe_tx_rows]}
    try:
        ai=investigate("Prepare a concise, evidence-grounded investigation brief for this account.",evidence)
    except AIUnavailable as exc:
        raise HTTPException(503,detail=str(exc))
    ai["risk_score"] = account["risk_score"]
    ai["risk_level"] = account["risk_level"]
    return {"account_id":account_id,"rule_based_report":make_report(account,tx_rows,_network(account_id,40)),"ai_analysis":ai}

@router.post("/ai/ask")
def ask_overview(body: AskRequest):
    result = _query_investigation(body)
    if result is not None:
        return result
    accounts, tx, data_source, directed, scored = _state()
    top = scored.sort_values(["risk_score", "account_id"], ascending=[False, True], kind="stable").head(12)
    top_accounts = [_ai_safe_account(_payload(row)) for row in top.to_dict("records")]
    top_score = int(top.iloc[0]["risk_score"]) if not top.empty else 0
    top_level = str(top.iloc[0]["risk_level"]) if not top.empty else "LOW"
    flags = scored["flags"].explode().dropna()
    evidence = {
        "scope": "dataset_overview",
        "data_source": data_source,
        "transaction_direction_known": directed,
        "total_accounts": int(len(scored)),
        "total_transactions": int(len(tx)),
        "total_transaction_amount": round(float(tx.amount.sum()), 2) if not tx.empty else 0.0,
        "high_risk_accounts": int((scored.risk_level == "HIGH").sum()),
        "medium_risk_accounts": int((scored.risk_level == "MEDIUM").sum()),
        "low_risk_accounts": int((scored.risk_level == "LOW").sum()),
        "flag_counts": {str(k): int(v) for k, v in flags.value_counts().items()},
        "top_priority_accounts": top_accounts,
        "transaction_ids": [],
    }
    answer = _answer_chat(body, evidence)
    answer.setdefault("answer", "")
    answer.setdefault("key_findings", [])
    answer.setdefault("recommended_actions", [])
    answer.setdefault("limitations", [])
    return {
        "account_id": "SYSTEM",
        "question": body.question,
        "risk_score": top_score,
        "risk_level": top_level,
        "evidence_transaction_ids": [],
        **answer,
    }

@router.get("/meta/ai-status")
def ai_status():
    from app.core.config import OPENAI_API_KEY, OPENAI_MODEL
    return {"configured":bool(OPENAI_API_KEY),"provider":"OpenAI" if OPENAI_API_KEY else None,
            "model":OPENAI_MODEL if OPENAI_API_KEY else None}
