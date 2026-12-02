import json

import numpy as np
import pandas as pd
import pytest

from app.ml import metrics as M
from app.ml.config import DataSpec, MLConfig
from app.ml.dataset import FEATURE_COLUMNS, LABEL_COLUMNS, feature_frame, prepare
from app.ml.models import ModelBundle, ModelIntegrityError
from app.ml.report import write_report
from app.ml.training import train_and_evaluate


def small_cfg(**kw) -> MLConfig:
    return MLConfig(
        train=DataSpec("train", 11, 400, 4000), validation=DataSpec("validation", 12, 300, 3000), test=DataSpec("test", 13, 300, 3000),
        rf_grid={"n_estimators": [40], "max_depth": [None, 6], "min_samples_leaf": [2]},
        iforest_params={"n_estimators": 50, "max_samples": "auto", "contamination": "auto"}, **kw)


@pytest.fixture(scope="module")
def trained():
    return train_and_evaluate(small_cfg())


# ---- metrics ----
def test_precision_recall_at_k_and_tie_handling():
    y = np.array([1, 0, 1, 0, 0])
    s = np.array([0.9, 0.8, 0.7, 0.1, 0.0])
    assert M.precision_recall_at_k(y, s, 2) == (0.5, 0.5)
    assert M.precision_recall_at_k(y, s, 3) == (pytest.approx(2 / 3), 1.0)
    assert M.precision_recall_at_k(y, s, 99)[0] == pytest.approx(0.4)   # K is clamped to the number of accounts


def test_evaluate_ranking_values_and_confusion_matrix():
    y = [1, 1, 0, 0, 0, 0, 0, 0, 0, 0]
    s = [0.9, 0.4, 0.8, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1]
    m = M.evaluate_ranking(y, s, alert_rate=0.2, top_k=(2,), threshold=0.5)
    assert m["at_alert_budget"]["flagged"] == 2 and (m["at_alert_budget"]["tp"], m["at_alert_budget"]["fp"]) == (1, 1)
    assert (m["at_alert_budget"]["fn"], m["at_alert_budget"]["tn"]) == (1, 7)
    assert m["at_threshold"]["precision"] == 0.5 and m["at_threshold"]["recall"] == 0.5
    assert m["all_negative_accuracy"] == 0.8 and 0 < m["pr_auc"] < 1 and 0.5 < m["roc_auc"] < 1


def test_single_class_is_reported_not_crashed():
    assert "note" in M.evaluate_ranking([0, 0, 0], [0.1, 0.2, 0.3], alert_rate=0.5, top_k=(1,))


def test_best_f1_threshold_tunes_on_given_data():
    assert M.best_f1_threshold([1, 1, 0, 0], [0.9, 0.8, 0.3, 0.1]) == 0.8


# ---- leakage ----
def test_features_contain_no_labels_or_identifiers():
    assert not set(FEATURE_COLUMNS) & LABEL_COLUMNS
    assert not any("scenario" in c or "label" in c or "mule" in c or "id" == c for c in FEATURE_COLUMNS)


def test_feature_frame_takes_no_label_input_and_is_label_independent():
    import inspect
    from app.synthetic.generator import GeneratorConfig, generate
    assert set(inspect.signature(feature_frame).parameters) == {"accounts", "tx", "directed"}
    ds = generate(GeneratorConfig(n_accounts=100, n_transactions=1000, seed=5))
    f = feature_frame(ds.accounts, ds.transactions)
    assert list(f.columns) == list(FEATURE_COLUMNS) and not set(f.columns) & LABEL_COLUMNS


def test_splits_do_not_share_scenarios_or_accounts():
    cfg = small_cfg()
    from app.ml.training import build_split
    a, b = build_split(cfg.train), build_split(cfg.validation)
    sa, sb = set(a.labels.scenario_id.dropna()), set(b.labels.scenario_id.dropna())
    assert len(sa) > 0 and len(sb) > 0
    assert a.spec.seed != b.spec.seed and not a.accounts.equals(b.accounts)


def test_prepare_is_fixed_order_finite_and_caps_flow_ratio():
    df = pd.DataFrame([{c: np.nan for c in FEATURE_COLUMNS}], index=["A"])
    df["flow_ratio"] = 5000.0
    x = prepare(df)
    assert x.shape == (1, len(FEATURE_COLUMNS)) and np.isfinite(x).all()
    assert x[0, FEATURE_COLUMNS.index("flow_ratio")] == 10.0 and x[0, FEATURE_COLUMNS.index("pagerank")] == -1.0


# ---- training, persistence, inference ----
def test_training_beats_chance_and_reports_all_models(trained):
    bundle, report = trained
    for split in ("validation", "test"):
        assert set(report["models"][split]) == {"rule_baseline", "isolation_forest", "random_forest"}
    rf = report["models"]["test"]["random_forest"]
    assert rf["pr_auc"] > 3 * rf["prevalence"] and rf["roc_auc"] > 0.7
    assert bundle.metadata["labels_not_used_by"] == ["isolation_forest", "features", "rule_baseline"]
    assert report["hyperparameter_search"]["selected"]["params"] in [t["params"] for t in report["hyperparameter_search"]["trials"]]


def test_training_is_reproducible():
    _, r1 = train_and_evaluate(small_cfg())
    _, r2 = train_and_evaluate(small_cfg())
    for r in (r1, r2):
        r.pop("_curves"), r.pop("_confusion_threshold")
    assert r1["models"] == r2["models"] and r1["model_version"] == r2["model_version"]


def test_save_load_roundtrip_gives_identical_scores(trained, tmp_path):
    bundle, _ = trained
    bundle.save(tmp_path)
    loaded = ModelBundle.load(tmp_path)
    from app.ml.training import build_split
    feats = build_split(small_cfg().test).features
    pd.testing.assert_frame_equal(bundle.predict(feats), loaded.predict(feats))
    meta = json.loads((tmp_path / "metadata.json").read_text())
    assert meta["model_version"] == bundle.version and len(meta["artifact_sha256"]) == 64 and "scikit-learn" in meta["library_versions"]


def test_tampered_model_file_is_rejected(trained, tmp_path):
    trained[0].save(tmp_path)
    with (tmp_path / "model.joblib").open("ab") as fh:
        fh.write(b"x")
    with pytest.raises(ModelIntegrityError):
        ModelBundle.load(tmp_path)
    with pytest.raises(FileNotFoundError):
        ModelBundle.load(tmp_path / "missing")


def test_predict_outputs_and_percentiles(trained):
    from app.ml.training import build_split
    feats = build_split(small_cfg().test).features
    out = trained[0].predict(feats)
    assert out.index.equals(feats.index) and out["ml_score"].between(0, 1).all()
    assert out["anomaly_percentile"].between(0, 100).all() and out["anomaly_percentile"].max() == pytest.approx(100)
    assert trained[0].predict(feats.iloc[0:0]).empty


def test_explanation_is_sorted_and_names_real_features(trained):
    from app.ml.training import build_split
    feats = build_split(small_cfg().test).features
    top = trained[0].predict(feats)["ml_score"].idxmax()
    exp = trained[0].explain(feats, top, top_n=4)
    assert len(exp) == 4 and {e["feature"] for e in exp} <= set(FEATURE_COLUMNS)
    assert [abs(e["contribution"]) for e in exp] == sorted((abs(e["contribution"]) for e in exp), reverse=True)
    with pytest.raises(KeyError):
        trained[0].explain(feats, "NOPE")


def test_report_files_are_written(trained, tmp_path):
    _, report = train_and_evaluate(small_cfg())
    files = write_report(report, tmp_path)
    names = {f.name for f in files}
    assert {"evaluation.json", "evaluation.md", "precision_recall.png", "roc.png", "confusion_matrix.png", "feature_importance.png"} <= names
    assert all(f.stat().st_size > 0 for f in files)
    text = (tmp_path / "evaluation.md").read_text()
    assert "synthetic" in text and "Precision@10/20/50" in text and "Why not accuracy" in text
    assert "_curves" not in json.loads((tmp_path / "evaluation.json").read_text())
