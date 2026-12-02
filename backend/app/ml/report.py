"""Write the evaluation report: JSON, Markdown and plots."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import precision_recall_curve, roc_curve  # noqa: E402

COLORS = {"rule_baseline": "#6b7280", "isolation_forest": "#d97706", "random_forest": "#2563eb"}
LABELS = {"rule_baseline": "Rule baseline", "isolation_forest": "Isolation Forest (unsupervised)", "random_forest": "Random Forest (supervised)"}
STYLES = {"rule_baseline": "--", "isolation_forest": ":", "random_forest": "-"}


def write_report(report: dict[str, Any], directory: Path) -> list[Path]:
    """Write evaluation.json, evaluation.md and plots/*.png into `directory`. Returns the files written."""
    directory.mkdir(parents=True, exist_ok=True)
    plots = directory / "plots"
    plots.mkdir(exist_ok=True)
    curves = report.pop("_curves", {})
    threshold = report.pop("_confusion_threshold", None)
    written = []
    path = directory / "evaluation.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    written.append(path)
    if curves:
        written += _curve_plots(curves, plots, report["trivial_baselines"]["random_pr_auc_test"])
        written.append(_confusion_plot(curves["random_forest"], threshold, plots))
    written.append(_importance_plot(report["feature_importance"], plots))
    md = directory / "evaluation.md"
    md.write_text(render_markdown(report), encoding="utf-8")
    written.append(md)
    return written


def _curve_plots(curves, plots: Path, prevalence: float) -> list[Path]:
    out = []
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for name, (y, s) in curves.items():
        p, r, _ = precision_recall_curve(y, s)
        ax.plot(r, p, STYLES[name], color=COLORS[name], lw=2, label=LABELS[name])
    ax.axhline(prevalence, color="#9ca3af", lw=1, ls="-.", label=f"Random (prevalence {prevalence:.1%})")
    ax.set(xlabel="Recall", ylabel="Precision", title="Precision-recall on held-out synthetic test set", xlim=(0, 1), ylim=(0, 1.02))
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(alpha=0.3)
    out.append(_save(fig, plots / "precision_recall.png"))
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for name, (y, s) in curves.items():
        fpr, tpr, _ = roc_curve(y, s)
        ax.plot(fpr, tpr, STYLES[name], color=COLORS[name], lw=2, label=LABELS[name])
    ax.plot([0, 1], [0, 1], color="#9ca3af", lw=1, ls="-.", label="Random")
    ax.set(xlabel="False positive rate", ylabel="True positive rate", title="ROC on held-out synthetic test set")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.3)
    out.append(_save(fig, plots / "roc.png"))
    return out


def _confusion_plot(curve, threshold, plots: Path) -> Path:
    y, s = curve
    pred = (s >= threshold).astype(int)
    cm = np.array([[((y == 0) & (pred == 0)).sum(), ((y == 0) & (pred == 1)).sum()], [((y == 1) & (pred == 0)).sum(), ((y == 1) & (pred == 1)).sum()]])
    fig, ax = plt.subplots(figsize=(4.2, 3.8))
    ax.imshow(cm, cmap="Blues")
    for (i, j), v in np.ndenumerate(cm):
        ax.text(j, i, str(v), ha="center", va="center", fontsize=14, color="white" if v > cm.max() / 2 else "black")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["not flagged", "flagged"], yticklabels=["not mule", "mule"],
           title=f"Random Forest, threshold {threshold:.2f}\n(chosen on validation data)")
    return _save(fig, plots / "confusion_matrix.png")


def _importance_plot(items, plots: Path) -> Path:
    top = items[:12][::-1]
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.barh([d["feature"] for d in top], [d["impurity"] for d in top], color="#2563eb")
    ax.set(xlabel="Impurity-based importance", title="Random Forest feature importance")
    ax.grid(axis="x", alpha=0.3)
    return _save(fig, plots / "feature_importance.png")


def _save(fig, path: Path) -> Path:
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def _row(name: str, m: dict[str, Any]) -> str:
    b, k, r = m.get("at_alert_budget", {}), m.get("precision_at_k", {}), m.get("recall_at_k", {})
    return (f"| {LABELS[name]} | {m.get('pr_auc', '-')} | {m.get('roc_auc', '-')} | {b.get('precision', '-')} | {b.get('recall', '-')} | {b.get('f1', '-')} | "
            f"{k.get('10', '-')} / {k.get('20', '-')} / {k.get('50', '-')} | {r.get('50', '-')} |")


def render_markdown(report: dict[str, Any]) -> str:
    sp = report["splits"]
    lines = [
        f"# Model evaluation ({report['model_version']})", "",
        "**All results are on synthetic data from one generator. They are not evidence of real-world detection accuracy.**", "",
        f"Train: {sp['train']['accounts']} accounts ({sp['train']['positives']} mules, seed {sp['train']['seed']}). "
        f"Validation: {sp['validation']['accounts']} ({sp['validation']['positives']}, seed {sp['validation']['seed']}). "
        f"Test: {sp['test']['accounts']} ({sp['test']['positives']}, seed {sp['test']['seed']}).", "",
    ]
    for split in ("test", "validation"):
        lines += [f"## {split.capitalize()} set", "",
                  "| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 | Precision@10/20/50 | Recall@50 |", "|---|---|---|---|---|---|---|---|"]
        lines += [_row(n, m) for n, m in report["models"][split].items()]
        ab = next(iter(report["models"][split].values()))["at_alert_budget"]
        lines += ["", f"Precision, recall and F1 are at a fixed review budget: the top {ab['alert_rate']:.0%} of accounts ({ab['flagged']} accounts) flagged.", ""]
    rf = report["models"]["test"]["random_forest"]
    t = rf.get("at_threshold", {})
    lines += ["## Random Forest at the validation-tuned threshold (test set)", "",
              f"Threshold {t.get('threshold')}: precision {t.get('precision')}, recall {t.get('recall')}, F1 {t.get('f1')}, "
              f"TP {t.get('tp')}, FP {t.get('fp')}, FN {t.get('fn')}, TN {t.get('tn')}.", "",
              f"Why not accuracy: predicting \"nobody is a mule\" already gives accuracy {report['trivial_baselines']['all_negative_accuracy_test']} on the test set. "
              f"A random ranking has PR-AUC about {report['trivial_baselines']['random_pr_auc_test']}.", "",
              "## Which mule roles were found (test set, top 5% budget)", "", "| Role | Accounts | Random Forest flagged | Rule baseline flagged |", "|---|---|---|---|"]
    lines += [f"| {r['role']} | {r['accounts']} | {r['random_forest_flagged']} | {r['rule_baseline_flagged']} |" for r in report["test_recall_by_role"]]
    lines += ["", "## Feature importance (top 8)", "", "| Feature | Impurity | Permutation PR-AUC drop (validation) |", "|---|---|---|"]
    lines += [f"| {d['feature']} | {d['impurity']} | {d['permutation_pr_auc_drop']} |" for d in report["feature_importance"][:8]]
    lines += ["", "## Ablations (Random Forest PR-AUC)", "", "| Removed features | Validation | Test |", "|---|---|---|"]
    lines += [f"| {k.removeprefix('without_')} | {v['validation_pr_auc']} | {v['test_pr_auc']} |" for k, v in report["ablations"].items()]
    sel = report["hyperparameter_search"]["selected"]
    lines += ["", f"Selected Random Forest parameters (best validation PR-AUC of {len(report['hyperparameter_search']['trials'])} settings): `{sel['params']}`.", "",
              "Plots: `plots/precision_recall.png`, `plots/roc.png`, `plots/confusion_matrix.png`, `plots/feature_importance.png`.", ""]
    return "\n".join(lines)
