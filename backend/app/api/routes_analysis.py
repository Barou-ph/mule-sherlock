"""Dataset management, dashboard series, network overview, transactions and candidate paths."""
from __future__ import annotations

import json
import logging

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from app.core import config
from app.data import schemas as S
from app.graph.paths import find_candidate_paths
from app.services import dataset_service, stream_service
from app.services.data_loader import (
    active_dataset_id, available_datasets, get_spec, load_quality_report, set_active_dataset, DATASET_ID_RE,
)
from app.services.graph_engine import build_network, filter_transactions
from app.services.params import parse_ts
from app.services.serializers import records
from app.services.state import get_state, invalidate_cache

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
@router.get("/dashboard/timeseries")
def dashboard_timeseries(bucket: str = Query(default="day", pattern="^(day|week)$")):
    _, tx, _, _, scored = get_state()
    if tx.empty:
        return {"bucket": bucket, "points": []}
    high = set(scored.loc[scored.risk_level == "HIGH", "account_id"])
    ts = tx[S.TIMESTAMP]
    period = (ts.dt.floor("D") if bucket == "day"
              else ts.dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time)
    frame = pd.DataFrame({
        "period": period,
        "amount": tx[S.AMOUNT],
        "high": tx[S.SOURCE].isin(high) | tx[S.DESTINATION].isin(high),
    })
    grouped = frame.groupby("period").agg(
        transaction_count=("amount", "size"), total_amount=("amount", "sum"), high_risk_transaction_count=("high", "sum")
    ).reset_index()
    points = [{"period": pd.Timestamp(r.period).strftime("%Y-%m-%d"), "transaction_count": int(r.transaction_count),
               "total_amount": round(float(r.total_amount), 2),
               "high_risk_transaction_count": int(r.high_risk_transaction_count)} for r in grouped.itertuples()]
    return {"bucket": bucket, "points": points}


# --------------------------------------------------------------------------- #
# Datasets
# --------------------------------------------------------------------------- #
def _dataset_info(spec, active: str | None) -> dict:
    info = {"id": spec.id, "name": spec.name, "kind": spec.kind, "active": spec.id == active,
            "created_at": None, "summary": None}
    meta = spec.accounts_path.parent / "metadata.json"
    if spec.kind == "upload" and meta.exists():
        data = json.loads(meta.read_text(encoding="utf-8"))
        info["created_at"], info["summary"] = data.get("created_at"), data.get("summary")
    return info


@router.get("/datasets")
def list_datasets():
    active = active_dataset_id()
    return {"items": [_dataset_info(s, active) for s in available_datasets()], "active": active}


@router.get("/dataset/quality")
def dataset_quality():
    try:
        return load_quality_report()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


async def _read_limited(upload: UploadFile, label: str) -> bytes:
    name = (upload.filename or "").lower()
    if not name.endswith(".csv"):
        raise HTTPException(status_code=422, detail=f"The {label} file must be a .csv file.")
    chunks, size = [], 0
    while chunk := await upload.read(1024 * 1024):
        size += len(chunk)
        if size > config.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413,
                                detail=f"The {label} file exceeds the {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit.")
        chunks.append(chunk)
    return b"".join(chunks)


async def _validated(accounts: UploadFile, transactions: UploadFile):
    acc_bytes = await _read_limited(accounts, "accounts")
    tx_bytes = await _read_limited(transactions, "transactions")
    try:
        result, report = await run_in_threadpool(dataset_service.validate_upload, acc_bytes, tx_bytes)
    except ValueError as exc:  # includes SchemaError
        raise HTTPException(status_code=422, detail=str(exc))
    return acc_bytes, tx_bytes, result, report


def _validation_payload(result, report) -> dict:
    return {"summary": result.summary, "quality": report, "issues_sample": dataset_service.issues_sample(result),
            "usable": bool(len(result.accounts) and len(result.transactions))}


@router.post("/datasets/validate")
async def validate_dataset(accounts: UploadFile = File(...), transactions: UploadFile = File(...)):
    """Validate and preprocess two CSV files without storing them."""
    _, _, result, report = await _validated(accounts, transactions)
    return _validation_payload(result, report)


@router.post("/datasets", status_code=201)
async def create_dataset(accounts: UploadFile = File(...), transactions: UploadFile = File(...),
                         name: str = Form(default="Uploaded dataset", max_length=120)):
    """Validate, then store the raw files as a new dataset. Rows that fail validation are reported, not loaded."""
    acc_bytes, tx_bytes, result, report = await _validated(accounts, transactions)
    if not (len(result.accounts) and len(result.transactions)):
        raise HTTPException(status_code=422, detail="No valid accounts or transactions remain after validation; dataset not stored.")
    dataset_id = await run_in_threadpool(dataset_service.store_upload, name.strip() or "Uploaded dataset",
                                         acc_bytes, tx_bytes, result)
    logger.info("Stored dataset %s (%s)", dataset_id, result.summary)
    return {"dataset": _dataset_info(get_spec(dataset_id), active_dataset_id()), **_validation_payload(result, report)}


@router.post("/datasets/{dataset_id}/activate")
def activate_dataset(dataset_id: str):
    """Make a dataset the active one and run the analysis (scoring) on it."""
    if not DATASET_ID_RE.match(dataset_id) or get_spec(dataset_id) is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    stream_service.reset()
    invalidate_cache()
    set_active_dataset(dataset_id)
    accounts, tx, source, directed, scored = get_state()
    return {"dataset_id": dataset_id, "data_source": source, "accounts": int(len(accounts)),
            "transactions": int(len(tx)), "transaction_direction_known": directed,
            "high_risk_accounts": int((scored.risk_level == "HIGH").sum()),
            "medium_risk_accounts": int((scored.risk_level == "MEDIUM").sum())}


# --------------------------------------------------------------------------- #
# Network overview, transactions, paths
# --------------------------------------------------------------------------- #
@router.get("/network/overview")
def network_overview(
    max_nodes: int = Query(default=60, ge=5, le=150),
    seed_count: int = Query(default=12, ge=1, le=50),
    start: str | None = None,
    end: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    transaction_type: str | None = None,
):
    _, tx, _, directed, scored = get_state()
    view = filter_transactions(tx, parse_ts(start, "start"), parse_ts(end, "end"), min_amount, max_amount, transaction_type)
    net = build_network(view, scored, directed, focus=None, max_nodes=max_nodes, seed_count=seed_count)
    return {"directed": directed, **net, "filtered_transaction_count": int(len(view)),
            "note": None if directed else "Undirected relationship view: source sample does not explicitly identify sender and beneficiary."}


TX_SORT = {"timestamp", "amount"}


@router.get("/transactions")
def list_transactions(
    account_id: str | None = None,
    counterparty_id: str | None = Query(default=None, description="With account_id: only transfers between the two, either direction"),
    source_account_id: str | None = None,
    destination_account_id: str | None = None,
    start: str | None = None,
    end: str | None = None,
    min_amount: float | None = Query(default=None, ge=0),
    max_amount: float | None = Query(default=None, ge=0),
    transaction_type: str | None = None,
    sort: str = Query(default="timestamp"),
    order: str = Query(default="asc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
):
    if sort not in TX_SORT:
        raise HTTPException(status_code=422, detail=f"sort must be one of {sorted(TX_SORT)}")
    if counterparty_id and not account_id:
        raise HTTPException(status_code=422, detail="counterparty_id requires account_id.")
    _, tx, _, _, _ = get_state()
    view = filter_transactions(tx, parse_ts(start, "start"), parse_ts(end, "end"), min_amount, max_amount, transaction_type)
    src, dst = view[S.SOURCE].astype(str), view[S.DESTINATION].astype(str)
    if account_id and counterparty_id:
        view = view[((src == account_id) & (dst == counterparty_id)) | ((src == counterparty_id) & (dst == account_id))]
    elif account_id:
        view = view[(src == account_id) | (dst == account_id)]
    if source_account_id:
        view = view[view[S.SOURCE].astype(str) == source_account_id]
    if destination_account_id:
        view = view[view[S.DESTINATION].astype(str) == destination_account_id]
    view = view.sort_values([sort, S.TRANSACTION_ID], ascending=[order == "asc", True], kind="stable")
    total, begin = len(view), (page - 1) * page_size
    page_rows = view.iloc[begin:begin + page_size]
    items = [{"transaction_id": str(r[S.TRANSACTION_ID]), "timestamp": pd.Timestamp(r[S.TIMESTAMP]).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "source_account_id": str(r[S.SOURCE]), "destination_account_id": str(r[S.DESTINATION]),
              "amount": float(r[S.AMOUNT]), "currency": str(r.get(S.CURRENCY, "USD")),
              "transaction_type": str(r[S.TRANSACTION_TYPE]),
              "transaction_channel": None if pd.isna(r.get(S.TRANSACTION_CHANNEL)) else str(r.get(S.TRANSACTION_CHANNEL)),
              "transaction_status": str(r.get(S.TRANSACTION_STATUS, "COMPLETED"))} for _, r in page_rows.iterrows()]
    return {"items": items, "total": int(total), "page": page,
            "page_size": page_size, "total_amount": round(float(view[S.AMOUNT].sum()), 2)}


@router.get("/paths")
def candidate_paths(
    source: str = Query(min_length=1, max_length=64),
    target: str = Query(min_length=1, max_length=64),
    window_hours: float = Query(default=72.0, gt=0, le=720),
    max_hops: int = Query(default=4, ge=1, le=6),
    min_amount: float | None = Query(default=None, ge=0),
    max_paths: int = Query(default=20, ge=1, le=100),
):
    _, tx, _, directed, scored = get_state()
    known = set(scored.account_id)
    missing = [a for a in (source, target) if a not in known]
    if missing:
        raise HTTPException(status_code=404, detail=f"Account not found: {', '.join(missing)}")
    if source == target:
        raise HTTPException(status_code=422, detail="source and target must be different accounts.")
    if not directed:
        raise HTTPException(status_code=422, detail="Candidate paths need transaction direction, which this dataset does not provide.")
    return find_candidate_paths(tx, source, target, window_hours=window_hours, max_hops=max_hops,
                                min_amount=min_amount, max_paths=max_paths)
