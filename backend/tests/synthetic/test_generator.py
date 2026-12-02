import json

import pandas as pd
import pytest

from app.data import schemas as S
from app.data.pipeline import run_pipeline
from app.synthetic.generator import SCENARIO_TYPES, GeneratorConfig, generate, write_dataset


@pytest.fixture(scope="module")
def ds():
    return generate(GeneratorConfig(n_accounts=600, n_transactions=6000, suspicious_account_ratio=0.1, seed=7))


# ---------------------------------------------------------- reproducibility --
def test_same_seed_gives_identical_frames():
    cfg = GeneratorConfig(n_accounts=200, n_transactions=1500, seed=3)
    a, b = generate(cfg), generate(cfg)
    for name in ["accounts", "transactions", "label_accounts", "label_transactions", "scenarios"]:
        pd.testing.assert_frame_equal(getattr(a, name), getattr(b, name))


def test_same_seed_gives_identical_files(tmp_path):
    cfg = GeneratorConfig(n_accounts=200, n_transactions=1500, seed=3)
    p1 = write_dataset(generate(cfg), tmp_path / "one")
    p2 = write_dataset(generate(cfg), tmp_path / "two")
    for key in p1:
        assert p1[key].read_bytes() == p2[key].read_bytes(), key


def test_different_seed_changes_output():
    a = generate(GeneratorConfig(n_accounts=200, n_transactions=1500, seed=1))
    b = generate(GeneratorConfig(n_accounts=200, n_transactions=1500, seed=2))
    assert not a.transactions["amount"].equals(b.transactions["amount"])


# ------------------------------------------------------------- configuration --
def test_requested_sizes_are_honoured(ds):
    cfg = ds.config
    assert len(ds.accounts) == cfg.n_accounts
    assert len(ds.transactions) == cfg.n_transactions
    assert int(ds.label_accounts["is_mule"].sum()) == round(cfg.suspicious_account_ratio * cfg.n_accounts)


@pytest.mark.parametrize(
    "kwargs",
    [dict(n_accounts=10), dict(suspicious_account_ratio=0), dict(suspicious_account_ratio=0.9), dict(days=3),
     dict(scenario_weights={"nonsense": 1.0}), dict(scenario_weights={"fan_in": 0.0}), dict(currency="ZZZ")],
)
def test_invalid_config_rejected(kwargs):
    with pytest.raises(ValueError):
        generate(GeneratorConfig(**kwargs))


def test_too_few_transactions_for_scenarios_fails_clearly():
    with pytest.raises(ValueError, match="n_transactions"):
        generate(GeneratorConfig(n_accounts=400, n_transactions=100, suspicious_account_ratio=0.2))


def test_scenario_ratios_are_configurable():
    cfg = GeneratorConfig(n_accounts=800, n_transactions=8000, suspicious_account_ratio=0.1,
                          scenario_weights={"circular": 1.0}, ensure_scenario_coverage=False, seed=5)
    d = generate(cfg)
    types = set(d.scenarios["scenario_type"])
    assert types <= {"circular", "burst"}  # burst only absorbs leftover mules
    assert "circular" in types


def test_default_mix_covers_every_scenario_type():
    d = generate(GeneratorConfig(n_accounts=1000, n_transactions=10000, seed=42))
    assert set(SCENARIO_TYPES) <= set(d.scenarios["scenario_type"])


# ------------------------------------------------------- label consistency ----
def test_labels_align_with_data(ds):
    assert set(ds.label_accounts["account_id"]) == set(ds.accounts["account_id"])
    assert ds.label_accounts["account_id"].is_unique
    assert list(ds.label_transactions["transaction_id"]) == list(ds.transactions["transaction_id"])
    assert ds.transactions["transaction_id"].is_unique


def test_every_mule_has_scenario_and_suspicious_transactions(ds):
    la, lt, tx = ds.label_accounts, ds.label_transactions, ds.transactions
    mules = set(la.loc[la.is_mule, "account_id"])
    assert (la.loc[la.is_mule, "scenario_id"] != "").all()
    assert (la.loc[~la.is_mule & (la.scenario_type == "normal"), "scenario_id"] == "").all()
    susp = tx[lt["is_suspicious"].to_numpy()]
    touched = set(susp[S.SOURCE]) | set(susp[S.DESTINATION])
    assert mules <= touched


def test_every_suspicious_transaction_touches_a_mule(ds):
    mules = set(ds.label_accounts.loc[ds.label_accounts.is_mule, "account_id"])
    susp = ds.transactions[ds.label_transactions["is_suspicious"].to_numpy()]
    assert (susp[S.SOURCE].isin(mules) | susp[S.DESTINATION].isin(mules)).all()


def test_benign_lookalikes_are_not_labelled_suspicious(ds):
    lt = ds.label_transactions
    benign = lt["scenario_type"].str.startswith("benign")
    assert benign.any() and not lt.loc[benign, "is_suspicious"].any()
    la = ds.label_accounts
    assert not la.loc[la.scenario_type.str.startswith("benign"), "is_mule"].any()


def test_scenario_table_matches_transaction_labels(ds):
    counts = ds.label_transactions[ds.label_transactions.is_suspicious].groupby("scenario_id").size()
    for row in ds.scenarios.itertuples():
        assert counts[row.scenario_id] == row.n_transactions


# ----------------------------------------------------- leakage / realism -----
def test_labels_absent_from_model_input_tables(ds):
    assert not (set(ds.accounts.columns) | set(ds.transactions.columns)) & S.FORBIDDEN_FEATURE_COLUMNS


def test_identifiers_do_not_reveal_labels(ds):
    n = len(ds.accounts)
    mule_numbers = ds.label_accounts.loc[ds.label_accounts.is_mule, "account_id"].str[3:].astype(int)
    assert mule_numbers.max() - mule_numbers.min() > 0.7 * n  # spread across the id space, not a block


def test_account_attributes_do_not_perfectly_identify_mules(ds):
    merged = ds.accounts.merge(ds.label_accounts, on="account_id")
    for col in ["account_type", "account_status", "account_category", "country_code"]:
        mule_values = set(merged.loc[merged.is_mule, col])
        normal_values = set(merged.loc[~merged.is_mule, col])
        assert mule_values & normal_values, f"{col} separates classes completely"


def test_benign_hubs_create_fan_in_among_non_mules(ds):
    tx = ds.transactions
    peers = tx.groupby(S.DESTINATION)[S.SOURCE].nunique()
    mules = set(ds.label_accounts.loc[ds.label_accounts.is_mule, "account_id"])
    non_mule_hubs = [a for a, k in peers.items() if k >= 15 and a not in mules]
    assert non_mule_hubs, "expected legitimate accounts with many inbound counterparties"


def test_amount_distributions_overlap(ds):
    tx, lt = ds.transactions, ds.label_transactions
    sus = tx.loc[lt.is_suspicious.to_numpy(), "amount"]
    norm = tx.loc[~lt.is_suspicious.to_numpy(), "amount"]
    assert sus.min() < norm.median() * 3 and norm.max() > sus.median()


# ---------------------------------------------------------- output integrity --
def test_generated_data_passes_validation_cleanly(ds, tmp_path):
    paths = write_dataset(ds, tmp_path)
    result, report = run_pipeline(
        paths["accounts"], paths["transactions"], tmp_path / "proc",
        paths["labels_accounts"], paths["labels_transactions"],
    )
    assert result.summary["errors"] == 0 and result.summary["warnings"] == 0
    assert len(result.rejected_transactions) == 0 and len(result.rejected_accounts) == 0
    t = report["totals"]
    assert t["transactions_valid_included"] + t["transactions_excluded_by_status"] == len(ds.transactions)
    cd = report["class_distribution"]
    assert cd["labelled_accounts_missing_from_accounts"] == 0
    assert cd["labelled_transactions_missing_from_raw_transactions"] == 0
    assert cd["accounts_without_label"] == 0


def test_generated_transactions_satisfy_constraints(ds):
    tx = ds.transactions
    cfg = ds.config
    start = pd.Timestamp(cfg.start, tz="UTC")
    assert (tx["amount"] > 0).all()
    assert (tx[S.SOURCE] != tx[S.DESTINATION]).all()
    assert tx[S.TIMESTAMP].min() >= start
    assert tx[S.TIMESTAMP].max() < start + pd.Timedelta(days=cfg.days)
    assert tx[S.TIMESTAMP].is_monotonic_increasing
    assert set(tx[S.SOURCE]) | set(tx[S.DESTINATION]) <= set(ds.accounts["account_id"])
    assert (ds.accounts["account_opened_at"] < start).all()


def test_written_files_have_expected_shape(ds, tmp_path):
    paths = write_dataset(ds, tmp_path)
    assert pd.read_csv(paths["accounts"], dtype=str).columns.tolist() == S.ACCOUNT_COLUMNS
    assert pd.read_csv(paths["transactions"], dtype=str).columns.tolist() == S.TRANSACTION_COLUMNS
    assert pd.read_csv(paths["labels_accounts"]).columns.tolist() == S.LABEL_ACCOUNT_COLUMNS
    assert pd.read_csv(paths["labels_transactions"]).columns.tolist() == S.LABEL_TRANSACTION_COLUMNS
    assert len(pd.read_csv(paths["transactions"])) == len(ds.transactions)
    meta = json.loads(paths["metadata"].read_text())
    assert meta["counts"]["transactions"] == len(ds.transactions)
    assert meta["config"]["seed"] == ds.config.seed
    assert "evaluation only" in meta["notice"]
