"""Live transaction stream replay routes for realistic incremental demo."""
from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.graph.scoring import analyze
from app.services import stream_service
from app.services.data_loader import active_dataset_id, load_dataset
from app.services.state import attach_ml, get_analysis, invalidate_cache, set_cached_analysis

router = APIRouter(prefix="/api/v1/stream", tags=["stream"])


class StreamStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    initial_ratio: float = Field(default=0.9, ge=0.1, le=0.95)
    batch_size: int = Field(default=100, ge=1, le=5000)


class StreamStepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    batch_size: int | None = Field(default=None, ge=1, le=5000)


@router.get("/status")
def get_stream_status():
    return stream_service.status()


@router.post("/start")
async def start_stream(body: StreamStartRequest | None = None):
    body = body or StreamStartRequest()

    def work():
        t0 = time.perf_counter()
        # Always split from the full underlying dataset rather than an already-sliced stream.
        accounts, full_tx, source, directed = load_dataset()
        dataset_id = active_dataset_id()
        _, live_tx, _, _, st = stream_service.start(
            accounts,
            full_tx,
            source,
            directed,
            dataset_id,
            initial_ratio=body.initial_ratio,
            batch_size=body.batch_size,
        )
        analysis = analyze(accounts, live_tx, directed, source)
        attach_ml(analysis)
        set_cached_analysis(live_tx, analysis)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        st = stream_service.record_step_timing(elapsed_ms)
        return {
            "status": st,
            "elapsed_ms": round(elapsed_ms, 1),
            "high_risk_accounts": int((analysis.scored.risk_level == "HIGH").sum()),
            "medium_risk_accounts": int((analysis.scored.risk_level == "MEDIUM").sum()),
        }

    return await run_in_threadpool(work)


@router.post("/step")
async def step_stream(body: StreamStepRequest | None = None):
    body = body or StreamStepRequest()
    if not stream_service.is_active():
        raise HTTPException(status_code=409, detail="Stream session is not active. Start a stream first.")

    def work():
        t0 = time.perf_counter()
        _, _, prev_analysis = get_analysis()
        accounts, new_rows, live_tx, source, directed, st = stream_service.advance(body.batch_size)
        if new_rows.empty:
            return {
                "status": st,
                "ingested_count": 0,
                "elapsed_ms": 0.0,
                "transactions_sample": [],
                "score_changes": [],
                "escalated_count": 0,
                "high_risk_accounts": int((prev_analysis.scored.risk_level == "HIGH").sum()),
                "total_transactions": int(len(live_tx)),
            }
        next_analysis = analyze(accounts, live_tx, directed, source)
        attach_ml(next_analysis)
        set_cached_analysis(live_tx, next_analysis)
        tx_items, changes, escalated_count = stream_service.summarize_delta(
            prev_analysis, next_analysis, new_rows
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        st = stream_service.record_step_timing(elapsed_ms)
        return {
            "status": st,
            "ingested_count": int(len(new_rows)),
            "elapsed_ms": round(elapsed_ms, 1),
            "transactions_sample": tx_items,
            "score_changes": changes,
            "escalated_count": int(escalated_count),
            "high_risk_accounts": int((next_analysis.scored.risk_level == "HIGH").sum()),
            "total_transactions": int(len(live_tx)),
        }

    return await run_in_threadpool(work)


@router.post("/reset")
async def reset_stream():
    def work():
        st = stream_service.reset()
        invalidate_cache()
        _, tx, analysis = get_analysis()
        return {
            "status": st,
            "high_risk_accounts": int((analysis.scored.risk_level == "HIGH").sum()),
            "total_transactions": int(len(tx)),
        }

    return await run_in_threadpool(work)
