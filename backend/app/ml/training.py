"""Reproducible training and evaluation of the account-level models.

Data: three independently seeded synthetic datasets (train, validation, test). Accounts, amounts and scenario placement differ
between them, so no scenario appears in more than one split. This replaces a temporal split: labels are static per account, so
there is no label-time to split on. It is *not* a real-world holdout: all three sets come from one generator.

Features never include labels (see `dataset.FEATURE_COLUMNS`). Hyper-parameters are chosen on validation PR-AUC only; the test set is
used once, for the report.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score

from app.graph.scoring import analyze
from app.ml import metrics as M
from app.ml.config import DataSpec, MLConfig
from app.ml.dataset import FEATURE_COLUMNS, feature_frame, join_labels, prepare
from app.ml.models import ModelBundle, reference_stats
from app.synthetic.generator import GeneratorConfig, generate

logger = logging.getLogger(__name__)


@dataclass
class Split:
    spec: DataSpec
    accounts: pd.DataFrame
    tx: pd.DataFrame
    features: pd.DataFrame
    labels: pd.DataFrame
    rule_score: np.ndarray


def build_split(spec: DataSpec) -> Split:
    ds = generate(GeneratorConfig(n_accounts=spec.n_accounts, n_transactions=spec.n_transactions, seed=spec.seed))
    feats = feature_frame(ds.accounts, ds.transactions)
    labels = join_labels(feats, ds.label_accounts)
    # Rule baseline: the explainable rule score from the graph module. It uses the same transactions and no labels.
    scored = analyze(ds.accounts, ds.transactions, True, spec.name).scored.set_index("account_id")
    return Split(spec, ds.accounts, ds.transactions, feats, labels, scored.loc[feats.index, "risk_score"].to_numpy(dtype=float))


def _fit_rf(x, y, params: dict, seed: int) -> RandomForestClassifier:
    return RandomForestClassifier(
        **params, class_weight="balanced_subsample", n_jobs=1, random_state=seed,
    ).fit(x, y)


def model_version(cfg: MLConfig) -> str:
    digest = hashlib.sha256(json.dumps({"cfg": cfg.to_dict(), "features": FEATURE_COLUMNS}, sort_keys=True, default=str).encode()).hexdigest()[:8]
    return f"mule-rf-if-{digest}"


def train_and_evaluate(cfg: MLConfig | None = None, splits: dict[str, Split] | None = None) -> tuple[ModelBundle, dict[str, Any]]:
    """Train on `train`, tune on `validation`, report on `test`. Returns the bundle and the evaluation dictionary."""
    cfg = cfg or MLConfig()
    splits = splits or {s.name: build_split(s) for s in (cfg.train, cfg.validation, cfg.test)}
    tr, va, te = splits[cfg.train.name], splits[cfg.validation.name], splits[cfg.test.name]
    x_tr, y_tr = prepare(tr.features), tr.labels["is_mule"].to_numpy()
    x_va, y_va = prepare(va.features), va.labels["is_mule"].to_numpy()
    x_te, y_te = prepare(te.features), te.labels["is_mule"].to_numpy()

    # Hyper-parameter search on validation PR-AUC. Ties prefer the simpler (shallower, fewer trees) setting.
    keys = sorted(cfg.rf_grid)
    trials = []
    for combo in itertools.product(*(cfg.rf_grid[k] for k in keys)):
        params = dict(zip(keys, combo))
        rf = _fit_rf(x_tr, y_tr, params, cfg.random_state)
        ap = float(average_precision_score(y_va, rf.predict_proba(x_va)[:, 1]))
        trials.append({"params": params, "validation_pr_auc": round(ap, 4)})
    complexity = lambda t: (t["params"]["n_estimators"], t["params"]["max_depth"] or 10_000, -t["params"]["min_samples_leaf"])
    best = sorted(trials, key=lambda t: (-t["validation_pr_auc"], complexity(t)))[0]
    rf = _fit_rf(x_tr, y_tr, best["params"], cfg.random_state)
    iso = IsolationForest(**cfg.iforest_params, random_state=cfg.random_state).fit(x_tr)   # unsupervised: no labels

    scorers = {
        "rule_baseline": lambda s: s.rule_score,
        "isolation_forest": lambda s: -iso.score_samples(prepare(s.features)),
        "random_forest": lambda s: rf.predict_proba(prepare(s.features))[:, 1],
    }
    val_threshold = M.best_f1_threshold(y_va, scorers["random_forest"](va))
    report: dict[str, Any] = {"splits": {}, "models": {}}
    for split_name, split in (("validation", va), ("test", te)):
        y = split.labels["is_mule"].to_numpy()
        report["splits"][split_name] = {"seed": split.spec.seed, "accounts": len(y), "positives": int(y.sum())}
        report["models"][split_name] = {
            name: M.evaluate_ranking(y, fn(split), alert_rate=cfg.alert_rate, top_k=cfg.top_k,
                                     threshold=val_threshold if name == "random_forest" else (30.0 if name == "rule_baseline" else None))
            for name, fn in scorers.items()
        }
    report["splits"]["train"] = {"seed": tr.spec.seed, "accounts": len(y_tr), "positives": int(y_tr.sum())}
    report["trivial_baselines"] = {"all_negative_accuracy_test": round(float(1 - y_te.mean()), 4), "random_pr_auc_test": round(float(y_te.mean()), 4)}
    report["hyperparameter_search"] = {"selected": best, "trials": sorted(trials, key=lambda t: -t["validation_pr_auc"])}
    report["validation_f1_threshold"] = round(val_threshold, 4)

    # Per-role recall on the test set at the alert budget (labels used for evaluation only).
    test_scores = scorers["random_forest"](te)
    budget = max(1, int(round(cfg.alert_rate * len(y_te))))
    flagged = set(np.argsort(-test_scores, kind="mergesort")[:budget])
    rule_flagged = set(np.argsort(-te.rule_score, kind="mergesort")[:budget])
    rows = []
    for role, idx in te.labels.reset_index(drop=True).query("is_mule == 1").groupby("role").groups.items():
        rows.append({"role": role, "accounts": len(idx), "random_forest_flagged": sum(i in flagged for i in idx), "rule_baseline_flagged": sum(i in rule_flagged for i in idx)})
    report["test_recall_by_role"] = rows

    # Importance and ablations.
    perm = permutation_importance(rf, x_va, y_va, scoring="average_precision", n_repeats=10, random_state=cfg.random_state, n_jobs=1)
    report["feature_importance"] = sorted(
        [{"feature": f, "impurity": round(float(i), 4), "permutation_pr_auc_drop": round(float(p), 4)}
         for f, i, p in zip(FEATURE_COLUMNS, rf.feature_importances_, perm.importances_mean)],
        key=lambda d: -d["impurity"])
    report["ablations"] = {}
    for drop in (["account_age_days"], ["pagerank", "in_scc_size"]):
        cols = [i for i, c in enumerate(FEATURE_COLUMNS) if c not in drop]
        abl = _fit_rf(x_tr[:, cols], y_tr, best["params"], cfg.random_state)
        report["ablations"]["without_" + "+".join(drop)] = {
            "validation_pr_auc": round(float(average_precision_score(y_va, abl.predict_proba(x_va[:, cols])[:, 1])), 4),
            "test_pr_auc": round(float(average_precision_score(y_te, abl.predict_proba(x_te[:, cols])[:, 1])), 4)}

    version = model_version(cfg)
    metadata = {
        "model_version": version, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "task": "account-level mule triage (ranking)", "feature_columns": list(FEATURE_COLUMNS),
        "config": cfg.to_dict(), "selected_rf_params": best["params"], "validation_f1_threshold": round(val_threshold, 4),
        "training_data": {"kind": "synthetic", "spec": cfg.train.__dict__, "accounts": len(y_tr), "positives": int(y_tr.sum())},
        "labels_used_by": ["random_forest"], "labels_not_used_by": ["isolation_forest", "features", "rule_baseline"],
        "metrics": {"validation": report["models"]["validation"], "test": report["models"]["test"]},
        "notice": "Trained and evaluated on synthetic data only. Scores rank accounts for review and are not probabilities of wrongdoing.",
    }
    bundle = ModelBundle(rf, iso, reference_stats(tr.features), metadata)
    report["model_version"] = version
    # Raw scores for plotting only; `report.write_report` removes this key before serialising.
    report["_curves"] = {name: (y_te, np.asarray(fn(te), dtype=float)) for name, fn in scorers.items()}
    report["_confusion_threshold"] = val_threshold
    return bundle, report
