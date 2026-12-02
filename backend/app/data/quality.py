"""Data quality report.

The report is deterministic: it contains no wall-clock timestamps, so the same
input always yields byte-identical JSON.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.data import schemas as S
from app.data.validation import PreprocessResult

_QUANTILES = [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _py(value: Any) -> Any:
    """Convert numpy/pandas scalars into JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): _py(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_py(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return None if (value != value) else round(float(value), 6)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if value is pd.NaT or value is pd.NA:
        return None
    return value


def _describe(values: pd.Series) -> dict:
    values = values.dropna().astype(float)
    if values.empty:
        return {"count": 0}
    out = {
        "count": int(values.size),
        "min": values.min(),
        "max": values.max(),
        "mean": values.mean(),
        "std": values.std(ddof=0),
        "quantiles": {f"p{int(q * 100):02d}": values.quantile(q) for q in _QUANTILES},
    }
    return out


def _log_histogram(values: pd.Series, bins_per_decade: int = 2) -> list[dict]:
    values = values[values > 0].astype(float)
    if values.empty:
        return []
    lo, hi = np.floor(np.log10(values.min())), np.ceil(np.log10(values.max()))
    if hi <= lo:
        hi = lo + 1
    edges = 10 ** np.linspace(lo, hi, int((hi - lo) * bins_per_decade) + 1)
    counts, edges = np.histogram(values, bins=edges)
    return [
        {"lower": float(edges[i]), "upper": float(edges[i + 1]), "count": int(counts[i])}
        for i in range(len(counts))
    ]


def _count_histogram(counts: pd.Series) -> list[dict]:
    """Histogram of per-account transaction counts using fixed, readable buckets."""
    edges = [0, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, np.inf]
    cut = pd.cut(counts, bins=edges, right=False)
    vc = cut.value_counts(sort=False)
    return [
        {"bucket": f"[{iv.left:g}, {iv.right:g})" if np.isfinite(iv.right) else f"[{iv.left:g}, inf)", "accounts": int(n)}
        for iv, n in vc.items()
    ]


def build_quality_report(
    raw_accounts: pd.DataFrame,
    raw_transactions: pd.DataFrame,
    result: PreprocessResult,
    label_accounts: pd.DataFrame | None = None,
    label_transactions: pd.DataFrame | None = None,
    input_files: dict[str, str | Path] | None = None,
) -> dict:
    acc, tx = result.accounts, result.transactions
    issues = result.issues

    report: dict[str, Any] = {}
    if input_files:
        report["input_sha256"] = {k: sha256_file(v) for k, v in input_files.items()}

    # -- totals -------------------------------------------------------------------
    report["totals"] = {
        "accounts_raw_rows": len(raw_accounts),
        "accounts_valid": len(acc),
        "accounts_rejected": len(result.rejected_accounts),
        "transactions_raw_rows": len(raw_transactions),
        "transactions_valid_included": len(tx),
        "transactions_excluded_by_status": len(result.excluded_transactions),
        "transactions_rejected": len(result.rejected_transactions),
    }

    # -- missing values in the raw tables ---------------------------------------
    def _missing(df: pd.DataFrame) -> dict:
        tokens = {"", "nan", "none", "null", "n/a", "na", "nat"}
        return {
            col: int(df[col].map(lambda v: (not isinstance(v, str)) or v.strip().lower() in tokens).astype(bool).sum())
            for col in df.columns
        }

    report["missing_values"] = {"accounts": _missing(raw_accounts), "transactions": _missing(raw_transactions)}

    # -- duplicates and invalid records ------------------------------------------
    codes = issues[issues["severity"].isin(["error", "warning"])].groupby(["table", "code"]).size()
    by_code: dict[str, dict[str, int]] = {"accounts": {}, "transactions": {}}
    for (table, code), n in codes.items():
        by_code[table][code] = int(n)
    report["issue_counts"] = by_code
    report["duplicate_records"] = {
        "accounts": by_code["accounts"].get("DUPLICATE_ACCOUNT_ID", 0),
        "transactions_exact": by_code["transactions"].get("DUPLICATE_RECORD", 0),
        "transactions_id_conflict": by_code["transactions"].get("DUPLICATE_ID_CONFLICT", 0),
    }
    report["invalid_records"] = {
        "accounts_rejected": len(result.rejected_accounts),
        "transactions_rejected": len(result.rejected_transactions),
    }

    # -- distributions ------------------------------------------------------------
    report["amount_distribution"] = {**_describe(tx[S.AMOUNT]), "log10_histogram": _log_histogram(tx[S.AMOUNT])}

    if len(tx):
        per_account = pd.concat([tx[S.SOURCE], tx[S.DESTINATION]]).value_counts()
        per_account = per_account.reindex(acc[S.ACCOUNT_ID], fill_value=0)
        day = tx[S.TIMESTAMP].dt.floor("D")
        per_day = day.value_counts()
        report["transaction_frequency"] = {
            "per_account": _describe(per_account),
            "per_account_histogram": _count_histogram(per_account),
            "per_day": _describe(per_day),
        }
        report["unique_accounts"] = {
            "source": int(tx[S.SOURCE].nunique()),
            "destination": int(tx[S.DESTINATION].nunique()),
            "accounts_without_transactions": int((per_account == 0).sum()),
        }
        span = (tx[S.TIMESTAMP].max() - tx[S.TIMESTAMP].min())
        report["time_coverage"] = {
            "first_transaction": tx[S.TIMESTAMP].min(),
            "last_transaction": tx[S.TIMESTAMP].max(),
            "span_days": round(span.total_seconds() / 86400, 3),
            "distinct_days_with_activity": int(per_day.size),
        }
    else:
        report["transaction_frequency"] = {}
        report["unique_accounts"] = {"source": 0, "destination": 0, "accounts_without_transactions": len(acc)}
        report["time_coverage"] = {}

    report["categorical_distributions"] = {
        "account_type": acc[S.ACCOUNT_TYPE].value_counts().to_dict(),
        "account_status": acc[S.ACCOUNT_STATUS].value_counts().to_dict(),
        "transaction_type": tx[S.TRANSACTION_TYPE].value_counts().to_dict(),
        "currency": tx[S.CURRENCY].value_counts().to_dict(),
    }

    # -- ground-truth labels (synthetic data only) -------------------------------
    if label_accounts is not None:
        la = label_accounts
        known = set(acc[S.ACCOUNT_ID])
        mule = la["is_mule"].astype(str).str.lower().isin(["true", "1"])
        labels: dict[str, Any] = {
            "label_rows": len(la),
            "labelled_accounts_missing_from_accounts": int((~la["account_id"].isin(known)).sum()),
            "accounts_without_label": int((~acc[S.ACCOUNT_ID].isin(set(la["account_id"]))).sum()),
            "mule_accounts": int(mule.sum()),
            "mule_ratio": float(mule.mean()) if len(la) else 0.0,
            "scenario_type_counts": la.loc[mule, "scenario_type"].value_counts().to_dict(),
            "role_counts": la.loc[mule, "role"].value_counts().to_dict(),
        }
        if label_transactions is not None:
            susp = label_transactions["is_suspicious"].astype(str).str.lower().isin(["true", "1"])
            labels["transaction_label_rows"] = len(label_transactions)
            labels["suspicious_transactions"] = int(susp.sum())
            labels["suspicious_transaction_ratio"] = float(susp.mean()) if len(label_transactions) else 0.0
            # Checked against the raw file: status-filtered rows legitimately keep their labels.
            labels["labelled_transactions_missing_from_raw_transactions"] = int(
                (~label_transactions["transaction_id"].isin(set(raw_transactions[S.TRANSACTION_ID]))).sum()
            )
        report["class_distribution"] = labels
    else:
        report["class_distribution"] = None

    return _py(report)
