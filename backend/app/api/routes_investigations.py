"""Investigation cases: accounts, notes, evidence and the assembled brief."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from app.data import schemas as S
from app.schemas.investigations import (
    AccountRef, EvidenceCreate, InvestigationCreate, InvestigationList, InvestigationOut, InvestigationUpdate,
    NoteCreate,
)
from app.services.investigation_engine import make_report
from app.services.serializers import account_payload, records, transaction_records
from app.services.state import get_state
from app.storage import investigations as store

router = APIRouter(prefix="/api/v1/investigations", tags=["investigations"])

LIMITATIONS = [
    "A risk score prioritizes review; it is not proof that an account is involved in financial crime.",
    "Candidate paths show time-ordered connections between accounts, not that the same funds moved along them.",
    "Findings come from automated rules on the loaded dataset and need human review before any decision.",
    "Synthetic demo data says nothing about real-world detection accuracy.",
]


def _require(iid: str) -> dict:
    case = store.get(iid)
    if case is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return case


def _unknown_accounts(ids: list[str]) -> list[str]:
    *_, scored = get_state()
    known = set(scored.account_id)
    return [a for a in ids if a not in known]


class InvestigationWithEvidence(InvestigationCreate):
    expected_data_source: str | None = Field(default=None, max_length=128)
    evidence: list[EvidenceCreate] = Field(default_factory=list, max_length=20)


@router.post("", response_model=InvestigationOut, status_code=201)
def create_investigation(body: InvestigationWithEvidence):
    _, tx, source, _, scored = get_state()
    if body.expected_data_source is not None and body.expected_data_source != source:
        raise HTTPException(409, "The active dataset changed. Run the chat query again.")
    known_accounts = set(scored.account_id)
    bad = [account_id for account_id in body.account_ids if account_id not in known_accounts]
    if bad:
        raise HTTPException(404, f"Account not found: {', '.join(bad)}")
    if any(item.kind == "transaction" and len(item.transaction_ids) != 1 for item in body.evidence):
        raise HTTPException(422, "A transaction evidence item holds exactly one transaction id.")
    submitted_ids = {tid for item in body.evidence for tid in item.transaction_ids}
    missing = submitted_ids - set(tx.loc[tx[S.TRANSACTION_ID].isin(submitted_ids), S.TRANSACTION_ID]) if submitted_ids else set()
    if missing:
        raise HTTPException(404, "Transaction not found in the loaded dataset.")
    return store.create(body.title, body.description, body.account_ids, source, evidence=body.evidence)


@router.get("", response_model=InvestigationList)
def list_investigations(status: str | None = Query(default=None, pattern="^(open|in_review|closed)$"),
                        page: int = Query(default=1, ge=1), page_size: int = Query(default=25, ge=1, le=100)):
    items, total = store.list_all(status, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{investigation_id}", response_model=InvestigationOut)
def get_investigation(investigation_id: str):
    return _require(investigation_id)


@router.patch("/{investigation_id}", response_model=InvestigationOut)
def update_investigation(investigation_id: str, body: InvestigationUpdate):
    updated = store.update(investigation_id, **body.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return updated


@router.delete("/{investigation_id}", status_code=204)
def delete_investigation(investigation_id: str):
    if not store.delete(investigation_id):
        raise HTTPException(status_code=404, detail="Investigation not found")


@router.post("/{investigation_id}/accounts", response_model=InvestigationOut)
def add_account(investigation_id: str, body: AccountRef):
    _require(investigation_id)
    if _unknown_accounts([body.account_id]):
        raise HTTPException(status_code=404, detail=f"Account not found: {body.account_id}")
    return store.add_account(investigation_id, body.account_id)


@router.delete("/{investigation_id}/accounts/{account_id}", response_model=InvestigationOut)
def remove_account(investigation_id: str, account_id: str):
    _require(investigation_id)
    return store.remove_account(investigation_id, account_id)


@router.post("/{investigation_id}/notes", response_model=InvestigationOut, status_code=201)
def add_note(investigation_id: str, body: NoteCreate):
    _require(investigation_id)
    return store.add_note(investigation_id, body.body)


@router.post("/{investigation_id}/evidence", response_model=InvestigationOut, status_code=201)
def add_evidence(investigation_id: str, body: EvidenceCreate):
    _require(investigation_id)
    if body.kind == "transaction" and len(body.transaction_ids) != 1:
        raise HTTPException(status_code=422, detail="A transaction evidence item holds exactly one transaction id.")
    _, tx, _, _, _ = get_state()
    missing = sorted(set(body.transaction_ids) - set(tx[S.TRANSACTION_ID]))
    if missing:
        raise HTTPException(status_code=404, detail=f"Transaction not found in the loaded dataset: {', '.join(missing)}")
    return store.add_evidence(investigation_id, body.kind, body.transaction_ids, body.note)


@router.delete("/{investigation_id}/evidence/{evidence_id}", response_model=InvestigationOut)
def remove_evidence(investigation_id: str, evidence_id: str):
    _require(investigation_id)
    return store.remove_evidence(investigation_id, evidence_id)


def _resolve_evidence(case: dict, tx) -> list[dict]:
    wanted = {t for e in case["evidence"] for t in e["transaction_ids"]}
    found = tx[tx[S.TRANSACTION_ID].isin(wanted)].set_index(S.TRANSACTION_ID, drop=False)
    out = []
    for e in case["evidence"]:
        present = [t for t in e["transaction_ids"] if t in found.index]
        out.append({**e, "transactions": transaction_records(found.loc[present]) if present else [],
                    "missing_transaction_ids": [t for t in e["transaction_ids"] if t not in found.index]})
    return out


@router.get("/{investigation_id}/evidence")
def get_evidence(investigation_id: str):
    case = _require(investigation_id)
    _, tx, _, _, _ = get_state()
    return {"investigation_id": investigation_id, "items": _resolve_evidence(case, tx)}


@router.get("/{investigation_id}/brief")
def get_brief(investigation_id: str):
    """Case brief assembled only from stored case data and the loaded dataset."""
    case = _require(investigation_id)
    _, tx, source, _, scored = get_state()
    accounts = []
    for acct in case["account_ids"]:
        match = scored[scored.account_id == acct]
        if match.empty:
            accounts.append({"account_id": acct, "account": None, "report": None})
            continue
        payload = account_payload(match.iloc[0].to_dict())
        accounts.append({"account_id": acct, "account": payload, "report": make_report(payload)})
    return {
        "investigation": {k: case[k] for k in ("id", "title", "description", "status", "data_source", "created_at", "updated_at")},
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "current_data_source": source,
        "dataset_matches_case": source == case["data_source"],
        "accounts": accounts,
        "evidence": _resolve_evidence(case, tx),
        "notes": case["notes"],
        "limitations": LIMITATIONS,
        "human_review_required": True,
    }
