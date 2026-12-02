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
        "total_inflow": round(float(row.get("total_inflow") or 0), 2),
        "total_outflow": round(float(row.get("total_outflow") or 0), 2),
        "flags": list(row.get("flags") or []),
        "data_source": row.get("data_source"),
    }


def transaction_records(df: pd.DataFrame) -> list[dict]:
    """Return the public transaction contract without internal/provenance columns."""
    out = []
    for _, row in df.iterrows():
        out.append({
            "transaction_id": str(row.get("transaction_id", "")),
            "timestamp": iso(row.get("timestamp")),
            "source_account_id": str(row.get("source_account_id", row.get("source_account", ""))),
            "destination_account_id": str(row.get("destination_account_id", row.get("target_account", ""))),
            "amount": float(row.get("amount", 0) or 0),
            "currency": str(row.get("currency", "USD") or "USD"),
            "transaction_type": str(row.get("transaction_type", "TRANSFER") or "TRANSFER"),
            "transaction_channel": _text(row.get("transaction_channel")),
            "transaction_status": str(row.get("transaction_status", "COMPLETED") or "COMPLETED"),
        })
    return out
