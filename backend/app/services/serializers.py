"""JSON-safe serialization helpers shared by API routes."""
from __future__ import annotations

import pandas as pd

TS_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def iso(value) -> str | None:
    return None if value is None or pd.isna(value) else pd.Timestamp(value).strftime(TS_FORMAT)


def records(df: pd.DataFrame) -> list[dict]:
    """JSON-safe records: timestamps as ISO strings, missing values as None."""
    out = df.copy()
    for col in out.columns:
        if str(out[col].dtype).startswith("datetime"):
            out[col] = out[col].dt.strftime(TS_FORMAT)
    out = out.astype(object).where(out.notna(), None)
    return out.to_dict("records")


def _num(value, digits: int) -> float | None:
    return None if value is None or pd.isna(value) else round(float(value), digits)


def _text(value) -> str | None:
    return None if value is None or pd.isna(value) else str(value)


def account_payload(row: dict) -> dict:
    """Account summary for API clients.

    Only schema attributes and computed risk fields are exposed. Synthetic
    ground-truth labels live in separate files and are never returned.
    """
    return {
        "account_id": str(row["account_id"]),
        "account_type": _text(row.get("account_type")),
        "account_status": _text(row.get("account_status")),
        "account_category": _text(row.get("account_category")),
        "country_code": _text(row.get("country_code")),
        "account_opened_at": iso(row.get("account_opened_at")),
        "risk_score": int(row["risk_score"]),
        "risk_level": row["risk_level"],
        "category": row.get("category") or "no_pattern",
        "ml_score": _num(row.get("ml_score"), 4),
        "anomaly_percentile": _num(row.get("anomaly_percentile"), 1),
        "transaction_count": int(row.get("transaction_count", 0)),
        "counterparties": int(row.get("counterparties", 0)),
        "total_inflow": None if row.get("total_inflow") is None else round(float(row["total_inflow"]), 2),
        "total_outflow": None if row.get("total_outflow") is None else round(float(row["total_outflow"]), 2),
        "flags": list(row.get("flags") or []),
        "data_source": row.get("data_source"),
    }
