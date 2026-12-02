"""End-to-end ingestion: read raw CSVs, validate, normalize, report.

Raw input files are only read. Normalized tables, rejected rows, the issue log
and the quality report are written to a separate output directory.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from app.data import schemas as S
from app.data.quality import build_quality_report
from app.data.validation import (
    PreprocessResult,
    read_raw_csv,
    validate_accounts,
    validate_transactions,
)

logger = logging.getLogger(__name__)


def preprocess(
    raw_accounts: pd.DataFrame,
    raw_transactions: pd.DataFrame,
    cfg: S.ValidationConfig | None = None,
) -> PreprocessResult:
    """Validate and normalize in-memory raw tables (inputs are not modified)."""
    cfg = cfg or S.ValidationConfig()
    accounts, rej_accounts, acc_issues = validate_accounts(raw_accounts, cfg)
    tx, excluded, rej_tx, tx_issues = validate_transactions(raw_transactions, accounts, cfg)
    issues = pd.concat([acc_issues, tx_issues], ignore_index=True)
    summary = {
        "accounts_in": len(raw_accounts),
        "accounts_out": len(accounts),
        "accounts_rejected": len(rej_accounts),
        "transactions_in": len(raw_transactions),
        "transactions_out": len(tx),
        "transactions_excluded": len(excluded),
        "transactions_rejected": len(rej_tx),
        "errors": int((issues["severity"] == "error").sum()),
        "warnings": int((issues["severity"] == "warning").sum()),
    }
    logger.info("preprocess complete: %s", summary)
    return PreprocessResult(accounts, tx, excluded, rej_accounts, rej_tx, issues, summary)


def run_pipeline(
    accounts_path: str | Path,
    transactions_path: str | Path,
    out_dir: str | Path,
    labels_accounts_path: str | Path | None = None,
    labels_transactions_path: str | Path | None = None,
    cfg: S.ValidationConfig | None = None,
) -> tuple[PreprocessResult, dict]:
    """Read, validate, write outputs, and return (result, quality_report)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    raw_acc = read_raw_csv(accounts_path)
    raw_tx = read_raw_csv(transactions_path)
    result = preprocess(raw_acc, raw_tx, cfg)

    lab_acc = read_raw_csv(labels_accounts_path) if labels_accounts_path else None
    lab_tx = read_raw_csv(labels_transactions_path) if labels_transactions_path else None
    inputs = {"accounts": accounts_path, "transactions": transactions_path}
    if labels_accounts_path:
        inputs["labels_accounts"] = labels_accounts_path
    if labels_transactions_path:
        inputs["labels_transactions"] = labels_transactions_path
    report = build_quality_report(raw_acc, raw_tx, result, lab_acc, lab_tx, inputs)

    result.accounts.to_csv(out / "accounts_normalized.csv", index=False)
    result.transactions.to_csv(out / "transactions_normalized.csv", index=False)
    result.excluded_transactions.to_csv(out / "transactions_excluded.csv", index=False)
    result.rejected_accounts.to_csv(out / "accounts_rejected.csv", index=False)
    result.rejected_transactions.to_csv(out / "transactions_rejected.csv", index=False)
    result.issues.to_csv(out / "validation_issues.csv", index=False)
    with open(out / "quality_report.json", "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return result, report
