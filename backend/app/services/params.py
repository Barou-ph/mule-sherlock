"""Query-parameter parsing shared by routes."""
from __future__ import annotations

import pandas as pd
from fastapi import HTTPException


def parse_ts(value: str | None, name: str) -> pd.Timestamp | None:
    """Parse an ISO date or datetime; naive values are interpreted as UTC."""
    if value is None or value == "":
        return None
    try:
        ts = pd.Timestamp(value)
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail=f"{name} is not a valid ISO date or datetime.")
    if pd.isna(ts):
        raise HTTPException(status_code=422, detail=f"{name} is not a valid ISO date or datetime.")
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
