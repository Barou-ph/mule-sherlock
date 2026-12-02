"""Report generation and export."""
from __future__ import annotations

import logging
import re

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.reports.render import render_html
from app.reports.service import generate_report
from app.services.data_loader import active_dataset_id
from app.storage import artifacts
from app.storage import investigations as cases

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str = Field(min_length=1, max_length=64)
    investigation_id: str | None = Field(default=None, max_length=32)
    use_language_model: bool = Field(default=False, description="Ask the configured language model for the summary. Off by default; validated and discarded if it breaks the rules.")


@router.post("", status_code=201)
async def create_report(body: ReportRequest):
    """Generate and store a 13-section, evidence-referenced report for one account."""
    case = None
    if body.investigation_id:
        case = cases.get(body.investigation_id)
        if case is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
    try:
        return await run_in_threadpool(lambda: generate_report(body.account_id, investigation_id=body.investigation_id, case=case,
                                                               dataset_id=active_dataset_id(), use_llm=body.use_language_model))
    except KeyError:
        raise HTTPException(status_code=404, detail="Account not found")


@router.get("")
def list_reports(account_id: str | None = Query(default=None, max_length=64), limit: int = Query(default=50, ge=1, le=200)):
    return {"items": artifacts.list_reports(account_id, limit)}


@router.get("/{report_id}")
def get_report(report_id: str, format: str = Query(default="json", pattern="^(json|html)$")):
    """The stored report as JSON, or as a self-contained HTML page with `format=html`."""
    report = artifacts.get_report(report_id) if re.match(r"^RPT-\d{4,}$", report_id) else None
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if format == "html":
        return HTMLResponse(render_html(report), headers={"Content-Disposition": f'inline; filename="{report_id}.html"'})
    return report
