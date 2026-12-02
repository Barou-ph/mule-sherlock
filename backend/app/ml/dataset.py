"""Feature matrices and labels for the account-level task.

Task definitions (see docs/ml.md):
    account level      one row per account, target `is_mule`. Implemented here.
    transaction level  one row per transaction. Not implemented: labels exist but no model uses them.
    network level      one row per connected group. Not implemented; cluster rules cover it heuristically.

Labels come from the separate label files of the synthetic generator and are joined by account id *after* features are
built. `FEATURE_COLUMNS` is the only thing the models see, and a test checks that it contains no label column.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.graph.features import compute_account_features

FEATURE_COLUMNS: tuple[str, ...] = (
    "transaction_count", "counterparties", "in_count", "out_count", "in_amount", "out_amount",
    "in_unique_counterparties", "out_unique_counterparties", "weighted_degree", "flow_ratio", "tx_per_day",
    "avg_amount", "max_amount", "amount_cv", "active_days", "activity_span_hours", "burstiness",
    "max_events_in_window", "median_in_out_delay_hours", "account_age_days", "pagerank", "in_scc_size",
)

LABEL_COLUMNS = frozenset({"is_mule", "scenario_id", "scenario_type", "role"})

#: Value used where a feature is undefined (for example the delay for an account with no incoming transactions).
MISSING_FILL = -1.0
FLOW_RATIO_CAP = 10.0


def feature_frame(accounts: pd.DataFrame, tx: pd.DataFrame, directed: bool = True) -> pd.DataFrame:
    """Account features indexed by account id, restricted to `FEATURE_COLUMNS`. Never reads labels."""
    feats = compute_account_features(accounts, tx, directed).set_index("account_id")
    return feats.reindex(columns=list(FEATURE_COLUMNS))


def prepare(frame: pd.DataFrame) -> np.ndarray:
    """Deterministic model input: fixed column order, capped flow ratio, constant fill for undefined values."""
    x = frame.reindex(columns=list(FEATURE_COLUMNS)).astype(float).copy()
    x["flow_ratio"] = x["flow_ratio"].clip(upper=FLOW_RATIO_CAP)
    return x.fillna(MISSING_FILL).to_numpy()


def join_labels(features: pd.DataFrame, label_accounts: pd.DataFrame) -> pd.DataFrame:
    """Labels aligned to `features.index`: columns is_mule (int), scenario_id, scenario_type, role."""
    labels = label_accounts.set_index("account_id").reindex(features.index)
    out = pd.DataFrame(index=features.index)
    out["is_mule"] = labels["is_mule"].astype(bool).astype(int)
    for col in ("scenario_id", "scenario_type", "role"):
        out[col] = labels[col]
    return out
