"""Model bundle: trained estimators, reference statistics, metadata, save/load and inference.

Scores:
    ml_score        RandomForest probability for the positive class in [0, 1]. Under class weighting and synthetic
                    prevalence it is a ranking score, not a calibrated probability of wrongdoing.
    anomaly_score   IsolationForest anomaly score (higher = more unusual). Unsupervised, so it is a ranking of unusual
                    behaviour, never a probability. Reported with its percentile within the scored dataset.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import joblib
import numpy as np
import pandas as pd
from app.ml.dataset import FEATURE_COLUMNS, prepare

if TYPE_CHECKING:
    from sklearn.ensemble import IsolationForest, RandomForestClassifier

logger = logging.getLogger(__name__)

ARTIFACT = "model.joblib"
METADATA = "metadata.json"
NOTICE = ("Machine-learning scores rank accounts for human review. They are not probabilities of wrongdoing, were learned from "
          "synthetic data, and say nothing about real-world accuracy.")


class ModelIntegrityError(RuntimeError):
    """The model file does not match the checksum recorded in its metadata."""


@dataclass
class ModelBundle:
    classifier: RandomForestClassifier
    anomaly: IsolationForest
    reference: dict[str, dict[str, float]]          # per feature: median, scale (IQR, falling back to std)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def version(self) -> str:
        return str(self.metadata.get("model_version", "unversioned"))

    # ------------------------------------------------------------------ inference
    def predict(self, features: pd.DataFrame) -> pd.DataFrame:
        """Score processed account features (index = account id). Works on any frame with the feature columns."""
        if features.empty:
            return pd.DataFrame(columns=["ml_score", "anomaly_score", "anomaly_percentile"], index=features.index)
        x = prepare(features)
        proba = self.classifier.predict_proba(x)
        pos = list(self.classifier.classes_).index(1) if 1 in self.classifier.classes_ else None
        ml = proba[:, pos] if pos is not None else np.zeros(len(x))
        anomaly = -self.anomaly.score_samples(x)
        out = pd.DataFrame({"ml_score": ml, "anomaly_score": anomaly}, index=features.index)
        out["anomaly_percentile"] = out["anomaly_score"].rank(pct=True, method="average") * 100.0
        return out

    def explain(self, features: pd.DataFrame, account_id: str, top_n: int = 5) -> list[dict[str, Any]]:
        """Indicative drivers for one account.

        contribution = (robust z-score of the feature versus the training reference) x (RandomForest importance).
        It shows which important features are most unusual for this account. It is not an exact attribution such
        as SHAP and does not say how the model's output would change.
        """
        if account_id not in features.index:
            raise KeyError(account_id)
        row = features.loc[[account_id]]
        x = prepare(row)[0]
        out = []
        for name, value, imp in zip(FEATURE_COLUMNS, x, self.classifier.feature_importances_):
            ref = self.reference[name]
            z = (value - ref["median"]) / ref["scale"]
            out.append({
                "feature": name, "value": round(float(value), 4), "typical_value": round(ref["median"], 4),
                "z_score": round(float(z), 2), "importance": round(float(imp), 4), "contribution": round(float(z * imp), 4),
                "direction": "higher" if z > 0 else "lower" if z < 0 else "typical",
            })
        out.sort(key=lambda d: (-abs(d["contribution"]), d["feature"]))
        return out[:top_n]

    # ------------------------------------------------------------------ persistence
    def save(self, directory: Path) -> Path:
        import sklearn

        directory.mkdir(parents=True, exist_ok=True)
        path = directory / ARTIFACT
        joblib.dump({"classifier": self.classifier, "anomaly": self.anomaly, "reference": self.reference}, path)
        meta = dict(self.metadata)
        meta["artifact_sha256"] = _sha256(path)
        meta["library_versions"] = {"scikit-learn": sklearn.__version__, "joblib": joblib.__version__, "numpy": np.__version__}
        (directory / METADATA).write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
        self.metadata = meta
        return path

    @classmethod
    def load(cls, directory: Path) -> "ModelBundle":
        """Load a bundle after verifying its checksum. Only load model directories you created: joblib files are pickles."""
        meta_path, path = directory / METADATA, directory / ARTIFACT
        if not meta_path.is_file() or not path.is_file():
            raise FileNotFoundError(f"No model found in {directory}")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("artifact_sha256") != _sha256(path):
            raise ModelIntegrityError(f"Checksum mismatch for {path}; refusing to load.")
        if tuple(meta.get("feature_columns", ())) != FEATURE_COLUMNS:
            raise ValueError("Model was trained with a different feature set than this code version.")
        data = joblib.load(path)
        return cls(data["classifier"], data["anomaly"], data["reference"], meta)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def reference_stats(features: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Median and robust scale per feature, from the training data (after the same preparation as the models)."""
    x = pd.DataFrame(prepare(features), columns=list(FEATURE_COLUMNS))
    ref = {}
    for col in FEATURE_COLUMNS:
        s = x[col]
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        scale = float(q3 - q1)
        if scale <= 1e-9:
            scale = float(s.std(ddof=0))
        ref[col] = {"median": float(s.median()), "scale": scale if scale > 1e-9 else 1.0}
    return ref
