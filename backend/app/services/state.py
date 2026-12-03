"""Loaded dataset plus computed risk analysis and ML scores, cached until the dataset or model changes."""
from __future__ import annotations

import threading

import pandas as pd

from app.graph.scoring import AnalysisResult, analyze
from app.ml import inference
from app.services import stream_service
from app.services.data_loader import load_dataset

_lock = threading.Lock()
_cache: dict = {"tx": None, "model_dir": None, "model_version": None, "analysis": None, "accounts": None}


def invalidate_cache() -> None:
    with _lock:
        _cache.update(tx=None, model_dir=None, model_version=None, analysis=None, accounts=None)


def set_cached_analysis(tx: pd.DataFrame, analysis: AnalysisResult) -> None:
    bundle = inference.get_bundle()
    mdir = str(inference.model_dir())
    mver = bundle.version if bundle else None
    with _lock:
        _cache["tx"] = tx
        _cache["model_dir"] = mdir
        _cache["model_version"] = mver
        _cache["analysis"] = analysis


def attach_ml(analysis: AnalysisResult) -> AnalysisResult:
    """Attach account-level ML scores when the dataset is directed and a trained model is available."""
    scored = analysis.scored
    if not analysis.directed:
        analysis.ml = None
        analysis.ml_unavailable_reason = "Model scores require directed transactions."
        scored["ml_score"] = None
        scored["anomaly_percentile"] = None
        return analysis

    feats = analysis.features.set_index("account_id")
    ml_df = inference.score_features(feats)
    if ml_df is None:
        analysis.ml = None
        analysis.ml_unavailable_reason = inference.status().get("reason") or "No trained model available."
        scored["ml_score"] = None
        scored["anomaly_percentile"] = None
        return analysis

    analysis.ml = ml_df
    analysis.ml_unavailable_reason = None
    scored["ml_score"] = scored["account_id"].astype(str).map(ml_df["ml_score"])
    scored["anomaly_percentile"] = scored["account_id"].astype(str).map(ml_df["anomaly_percentile"])
    return analysis


def get_analysis() -> tuple[pd.DataFrame, pd.DataFrame, AnalysisResult]:
    """Return (accounts, transactions, AnalysisResult). Treat frames as read-only."""
    stream_data = stream_service.current_dataset()
    with _lock:
        accounts, tx, source, directed = stream_data if stream_data is not None else load_dataset()
        bundle = inference.get_bundle()
        mdir = str(inference.model_dir())
        mver = bundle.version if bundle else None
        if _cache["tx"] is not tx or _cache["model_dir"] != mdir or _cache["model_version"] != mver:
            analysis = analyze(accounts, tx, directed, source)
            attach_ml(analysis)
            _cache["tx"] = tx
            _cache["model_dir"] = mdir
            _cache["model_version"] = mver
            _cache["analysis"] = analysis
            _cache["accounts"] = accounts
        return accounts, tx, _cache["analysis"]


def get_state() -> tuple[pd.DataFrame, pd.DataFrame, str, bool, pd.DataFrame]:
    """Return (accounts, transactions, source, directed, scored). Treat frames as read-only."""
    accounts, tx, analysis = get_analysis()
    return accounts, tx, analysis.source, analysis.directed, analysis.scored
