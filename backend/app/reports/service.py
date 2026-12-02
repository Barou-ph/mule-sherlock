"""Report generation entry point used by the API."""
from __future__ import annotations

import logging
from typing import Any

from app.reports.builder import build_report, template_narrative, validate_report
from app.reports.evidence import collect_evidence
from app.reports.llm import LLMProvider, llm_narrative, provider_from_env
from app.services.state import get_analysis
from app.storage import artifacts

logger = logging.getLogger(__name__)

NARRATIVE_SECTIONS = ("risk", "indicators", "rules", "network", "model")


class ReportError(RuntimeError):
    """A generated report failed its own traceability check. This is a bug, not a user error."""


def generate_report(account_id: str, *, investigation_id: str | None = None, case: dict | None = None,
                    dataset_id: str | None = None, use_llm: bool = False, provider: LLMProvider | None = None) -> dict[str, Any]:
    """Build, validate and store a report. Raises KeyError for an unknown account."""
    accounts, tx, analysis = get_analysis()
    evidence = collect_evidence(account_id, accounts, tx, analysis, case=case)
    narrative, source, info = template_narrative(account_id, analysis, evidence), "template", None
    if use_llm:
        provider = provider or provider_from_env()
        if provider is None:
            info = {"used": False, "reason": "Language model is not enabled on this server."}
        else:
            draft = build_report("PREVIEW", "", account_id, analysis, evidence, dataset_id=dataset_id, investigation_id=investigation_id)
            facts = [s for sec in draft["sections"] if sec["key"] in NARRATIVE_SECTIONS for s in sec["statements"] if s["evidence_ids"]]
            parsed, info = llm_narrative(provider, facts, [e.to_dict() for e in evidence])
            if parsed:
                narrative, source = parsed + [s for s in narrative if s["kind"] == "limitation"][:1], "llm"

    def body(report_id: str, created_at: str) -> dict[str, Any]:
        report = build_report(report_id, created_at, account_id, analysis, evidence, dataset_id=dataset_id, investigation_id=investigation_id,
                              narrative=narrative, narrative_source=source, llm_info=info)
        problems = validate_report(report)
        if problems:
            logger.error("Report failed traceability check: %s", problems[:5])
            raise ReportError("Generated report failed its traceability check.")
        return report

    return artifacts.save_report(account_id, analysis.source, investigation_id, body)
