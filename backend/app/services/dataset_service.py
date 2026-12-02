"""Validation and storage of user-uploaded datasets."""
from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime, timezone

import pandas as pd

from app.core import config
from app.data.pipeline import preprocess
from app.data.quality import build_quality_report
from app.data.validation import PreprocessResult


def read_csv_bytes(data: bytes, label: str) -> pd.DataFrame:
    if not data.strip():
        raise ValueError(f"The {label} file is empty.")
    try:
        return pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ValueError(f"The {label} file is not a readable UTF-8 CSV file: {exc}") from exc


def validate_upload(accounts_bytes: bytes, transactions_bytes: bytes) -> tuple[PreprocessResult, dict]:
    """Run the full pipeline in memory. Raises ValueError/SchemaError with a user-readable message."""
    raw_acc = read_csv_bytes(accounts_bytes, "accounts")
    raw_tx = read_csv_bytes(transactions_bytes, "transactions")
    result = preprocess(raw_acc, raw_tx)
    return result, build_quality_report(raw_acc, raw_tx, result)


def issues_sample(result: PreprocessResult, limit: int = 100) -> list[dict]:
    issues = result.issues[result.issues["severity"].isin(["error", "warning"])].head(limit)
    return issues.astype(object).where(issues.notna(), None).to_dict("records")


def store_upload(name: str, accounts_bytes: bytes, transactions_bytes: bytes, result: PreprocessResult) -> str:
    digest = hashlib.sha256(accounts_bytes + b"|" + transactions_bytes).hexdigest()[:12]
    dataset_id = f"ds_{digest}"
    folder = config.UPLOAD_DIR / dataset_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "accounts.csv").write_bytes(accounts_bytes)
    (folder / "transactions.csv").write_bytes(transactions_bytes)
    result.accounts.to_csv(folder / "accounts_normalized.csv", index=False)
    result.transactions.to_csv(folder / "transactions_normalized.csv", index=False)
    quality = build_quality_report(read_csv_bytes(accounts_bytes, "accounts"), read_csv_bytes(transactions_bytes, "transactions"), result)
    (folder / "quality_report.json").write_text(json.dumps(quality, indent=2, default=str), encoding="utf-8")
    meta = {
        "name": name,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": result.summary,
    }
    (folder / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return dataset_id
