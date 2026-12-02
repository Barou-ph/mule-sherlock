"""Ranking and classification metrics for rare-positive account triage."""
from __future__ import annotations

from typing import Any, Sequence

import numpy as np
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score


def precision_recall_at_k(y_true: np.ndarray, score: np.ndarray, k: int) -> tuple[float, float]:
    """Precision@K and recall@K when the K highest-scored accounts are reviewed. Ties are broken by input order."""
    k = int(min(max(k, 1), len(y_true)))
    top = np.argsort(-score, kind="mergesort")[:k]
    hits = float(y_true[top].sum())
    positives = float(y_true.sum())
    return hits / k, (hits / positives if positives else float("nan"))


def evaluate_ranking(y_true: Sequence[int], score: Sequence[float], *, alert_rate: float, top_k: Sequence[int],
                     threshold: float | None = None) -> dict[str, Any]:
    """Metrics for one scorer on one labelled dataset.

    `alert_rate` fixes a review budget (flag the top share of accounts) so models with incomparable score scales
    can be compared. `threshold`, when given, adds metrics at that score cut-off (for example one tuned on validation data).
    """
    y = np.asarray(y_true, dtype=int)
    s = np.asarray(score, dtype=float)
    out: dict[str, Any] = {"n": int(len(y)), "positives": int(y.sum()), "prevalence": round(float(y.mean()), 4)}
    if y.min() == y.max():
        out["note"] = "Only one class present; ranking metrics are undefined."
        return out
    out["pr_auc"] = round(float(average_precision_score(y, s)), 4)
    out["roc_auc"] = round(float(roc_auc_score(y, s)), 4)
    budget = max(1, int(round(alert_rate * len(y))))
    p, r = precision_recall_at_k(y, s, budget)
    pred = np.zeros_like(y)
    pred[np.argsort(-s, kind="mergesort")[:budget]] = 1
    out["at_alert_budget"] = {
        "alert_rate": alert_rate, "flagged": budget, "precision": round(p, 4), "recall": round(r, 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4), **_confusion(y, pred),
    }
    out["precision_at_k"] = {}
    out["recall_at_k"] = {}
    for k in top_k:
        pk, rk = precision_recall_at_k(y, s, k)
        out["precision_at_k"][str(k)] = round(pk, 4)
        out["recall_at_k"][str(k)] = round(rk, 4)
    rp, rr = precision_recall_at_k(y, s, int(y.sum()))
    out["r_precision"] = round(rp, 4)
    if threshold is not None:
        pred_t = (s >= threshold).astype(int)
        out["at_threshold"] = {
            "threshold": round(float(threshold), 4), "flagged": int(pred_t.sum()),
            "precision": round(float(precision_score(y, pred_t, zero_division=0)), 4),
            "recall": round(float(recall_score(y, pred_t, zero_division=0)), 4),
            "f1": round(float(f1_score(y, pred_t, zero_division=0)), 4), **_confusion(y, pred_t),
        }
    # Accuracy is reported only to show why it is not used: predicting "nobody is a mule" scores well on it.
    out["all_negative_accuracy"] = round(float(1 - y.mean()), 4)
    return out


def _confusion(y: np.ndarray, pred: np.ndarray) -> dict[str, int]:
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}


def best_f1_threshold(y_true: Sequence[int], score: Sequence[float]) -> float:
    """Score cut-off that maximises F1 on the given data (use validation data, never the test set)."""
    y, s = np.asarray(y_true, dtype=int), np.asarray(score, dtype=float)
    best, best_t = -1.0, float(s.max())
    for t in np.unique(s):
        f = f1_score(y, (s >= t).astype(int), zero_division=0)
        if f > best:
            best, best_t = f, float(t)
    return best_t
