"""Inference for the API. Loads a saved bundle; never trains."""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import pandas as pd

from app.core import config
from app.ml.models import NOTICE, ModelBundle, ModelIntegrityError

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_cached: dict[str, Any] = {"dir": None, "bundle": None, "error": None}


def model_dir() -> Path:
    return config.model_dir()


def get_bundle() -> ModelBundle | None:
    """The saved model, or None when none has been trained or it cannot be loaded (the reason is logged)."""
    directory = model_dir()
    with _lock:
        if _cached["dir"] != directory:
            _cached.update(dir=directory, bundle=None, error=None)
            try:
                _cached["bundle"] = ModelBundle.load(directory)
                logger.info("Loaded model %s", _cached["bundle"].version)
            except FileNotFoundError:
                _cached["error"] = "No trained model found. Run `python -m scripts.train_model` in backend/."
            except (ModelIntegrityError, ValueError, KeyError, OSError) as exc:
                logger.error("Could not load model from %s: %s", directory, exc)
                _cached["error"] = f"Model could not be loaded: {exc}"
        return _cached["bundle"]


def reset_cache() -> None:
    with _lock:
        _cached.update(dir=None, bundle=None, error=None)


def status() -> dict[str, Any]:
    bundle = get_bundle()
    if bundle is None:
        return {"available": False, "reason": _cached["error"], "notice": NOTICE}
    m = bundle.metadata
    return {"available": True, "model_version": bundle.version, "created_at": m.get("created_at"), "task": m.get("task"),
            "training_data": m.get("training_data"), "feature_columns": m.get("feature_columns"),
            "selected_rf_params": m.get("selected_rf_params"), "metrics": m.get("metrics"), "notice": NOTICE}


def score_features(features: pd.DataFrame) -> pd.DataFrame | None:
    """Score processed features, or None when no model is available."""
    bundle = get_bundle()
    return None if bundle is None else bundle.predict(features)
