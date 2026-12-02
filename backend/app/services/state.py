"""Loaded dataset plus its analysis (features, detections, rule scores, ML scores), cached until the dataset or model changes."""
from __future__ import annotations

import logging
import threading

import numpy as np
import pandas as pd

from app.graph.scoring import AnalysisResult, analyze
from app.ml import inference
from app.services.data_loader import load_dataset

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_cache: dict = {"tx": None, "analysis": None, "frames": None, "model": "unset"}


def attach_ml(analysis: AnalysisResult) -> None:
    """Score the analysis's features with the saved model (if any) and add ml_score / anomaly_percentile columns."""
    scored = analysis.scored.drop(columns=["ml_score", "anomaly_percentile"], errors="ignore")
    analysis.ml, analysis.ml_unavailable_reason = None, None
    if not analysis.directed:
        analysis.ml_unavailable_reason = "The model needs transaction direction, which this dataset does not provide."
    else:
        feats = analysis.features.set_index("account_id")
        out = inference.score_features(feats)
        if out is None:
            analysis.ml_unavailable_reason = inference.status().get("reason")
        else:
            analysis.ml = out
    if analysis.ml is not None:
        scored["ml_score"] = scored["account_id"].map(analysis.ml["ml_score"]).astype(float)
        scored["anomaly_percentile"] = scored["account_id"].map(analysis.ml["anomaly_percentile"]).astype(float)
    else:
        scored["ml_score"] = np.nan
        scored["anomaly_percentile"] = np.nan
    analysis.scored = scored


def get_analysis() -> tuple[pd.DataFrame, pd.DataFrame, AnalysisResult]:
    """Return (accounts, transactions, analysis) for the active dataset with default configuration.

    `load_dataset` returns the same cached objects until files or the active dataset change, so object
    identity is a safe cache key (the cache holds a reference, so ids cannot be reused). Treat frames as read-only.
    """
    accounts, tx, source, directed = load_dataset()
    bundle = inference.get_bundle()
    model_key = bundle.version if bundle else None
    with _lock:
        if _cache["tx"] is not tx:
            logger.info("Running analysis for source %s (%d accounts, %d transactions)", source, len(accounts), len(tx))
            _cache["analysis"] = analyze(accounts, tx, directed, source)
            _cache["frames"] = (accounts, tx)
            _cache["tx"] = tx
            _cache["model"] = "unset"
        if _cache["model"] != model_key:
            attach_ml(_cache["analysis"])
            _cache["model"] = model_key
        accts, txs = _cache["frames"]
        return accts, txs, _cache["analysis"]


def get_state() -> tuple[pd.DataFrame, pd.DataFrame, str, bool, pd.DataFrame]:
    """Return (accounts, transactions, source, directed, scored). Treat frames as read-only."""
    accounts, tx, analysis = get_analysis()
    return accounts, tx, analysis.source, analysis.directed, analysis.scored
