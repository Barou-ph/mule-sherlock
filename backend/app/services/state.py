"""Loaded dataset plus computed risk scores, cached until the dataset changes."""
from __future__ import annotations

import threading

import pandas as pd

from app.services.data_loader import load_dataset
from app.services.risk_engine import build_account_features, score_accounts

_lock = threading.Lock()
_cache: dict = {"tx": None, "value": None}


def get_state() -> tuple[pd.DataFrame, pd.DataFrame, str, bool, pd.DataFrame]:
    """Return (accounts, transactions, source, directed, scored). Treat frames as read-only."""
    accounts, tx, source, directed = load_dataset()
    with _lock:
        # load_dataset returns the same cached objects until files or the active dataset change,
        # so object identity is a safe cache key (the cache holds a reference, so ids cannot be reused).
        if _cache["tx"] is not tx:
            features = build_account_features(accounts, tx, directed)
            scored = score_accounts(accounts, features, directed, source)
            _cache["tx"], _cache["value"] = tx, (accounts, tx, source, directed, scored)
        return _cache["value"]
