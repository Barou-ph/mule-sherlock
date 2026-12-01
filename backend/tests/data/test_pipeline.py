import json

import pandas as pd
import pytest

from app.data import schemas as S
from app.data.adapters import amlsim_to_canonical
from app.data.pipeline import preprocess, run_pipeline
from app.data.validation import SchemaError
from app.synthetic.generator import GeneratorConfig, generate, write_dataset


@pytest.fixture(scope="module")
def dataset_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("ds")
    write_dataset(generate(GeneratorConfig(n_accounts=150, n_transactions=1200, suspicious_account_ratio=0.1, seed=11)), d)
    return d


def _corrupt(src_dir, dst_dir):
    """Copy the dataset and inject known defects into the transaction file."""
    dst_dir.mkdir()
    for f in src_dir.iterdir():
        (dst_dir / f.name).write_bytes(f.read_bytes())
    lines = (dst_dir / "transactions.csv").read_text().splitlines()
    header, body = lines[0], lines[1:]
    body[0] = body[0].replace(body[0].split(",")[4], "-1")        # non-positive amount
    body[1] = body[1].replace(body[1].split(",")[2], "ACC999999")  # unknown source
    body.append(body[5])                                            # exact duplicate
    body.append(",".join(["TXBAD"] + body[6].split(",")[1:4] + ["notanumber"] + body[6].split(",")[5:]))
    (dst_dir / "transactions.csv").write_text("\n".join([header] + body) + "\n")
    return dst_dir


def test_quality_report_contents(dataset_dir, tmp_path):
    _, rep = run_pipeline(dataset_dir / "accounts.csv", dataset_dir / "transactions.csv", tmp_path,
                          dataset_dir / "labels_accounts.csv", dataset_dir / "labels_transactions.csv")
    for key in ["totals", "missing_values", "duplicate_records", "invalid_records", "amount_distribution",
                "transaction_frequency", "unique_accounts", "time_coverage", "class_distribution", "input_sha256"]:
        assert key in rep, key
    assert rep["totals"]["accounts_raw_rows"] == 150 and rep["totals"]["transactions_raw_rows"] == 1200
    assert rep["unique_accounts"]["source"] > 0 and rep["unique_accounts"]["destination"] > 0
    assert rep["time_coverage"]["span_days"] > 60
    assert rep["amount_distribution"]["quantiles"]["p50"] > 0
    assert rep["class_distribution"]["mule_accounts"] == 15
    assert sum(b["count"] for b in rep["amount_distribution"]["log10_histogram"]) == rep["amount_distribution"]["count"]
    assert (tmp_path / "quality_report.json").exists()


def test_report_is_reproducible(dataset_dir, tmp_path):
    args = (dataset_dir / "accounts.csv", dataset_dir / "transactions.csv")
    run_pipeline(*args, tmp_path / "a")
    run_pipeline(*args, tmp_path / "b")
    assert (tmp_path / "a" / "quality_report.json").read_bytes() == (tmp_path / "b" / "quality_report.json").read_bytes()
    for name in ["accounts_normalized.csv", "transactions_normalized.csv", "validation_issues.csv"]:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_raw_files_untouched(dataset_dir, tmp_path):
    before = {p.name: p.read_bytes() for p in dataset_dir.iterdir()}
    run_pipeline(dataset_dir / "accounts.csv", dataset_dir / "transactions.csv", tmp_path)
    assert before == {p.name: p.read_bytes() for p in dataset_dir.iterdir()}


def test_defects_are_reported_not_hidden(dataset_dir, tmp_path):
    bad = _corrupt(dataset_dir, tmp_path / "bad")
    res, rep = run_pipeline(bad / "accounts.csv", bad / "transactions.csv", tmp_path / "out")
    assert res.summary["transactions_rejected"] == 4
    assert rep["duplicate_records"]["transactions_exact"] == 1
    counts = rep["issue_counts"]["transactions"]
    assert counts["NON_POSITIVE_AMOUNT"] == 1 and counts["UNKNOWN_SOURCE_ACCOUNT"] == 1
    assert counts["INVALID_AMOUNT_FORMAT"] == 1
    rejected = pd.read_csv(tmp_path / "out" / "transactions_rejected.csv", dtype=str)
    assert len(rejected) == 4 and rejected["rejection_reasons"].notna().all()
    t = rep["totals"]
    assert t["transactions_valid_included"] + t["transactions_excluded_by_status"] + t["transactions_rejected"] == t["transactions_raw_rows"]


def test_normalized_output_is_typed(dataset_dir, tmp_path):
    res, _ = run_pipeline(dataset_dir / "accounts.csv", dataset_dir / "transactions.csv", tmp_path)
    tx = res.transactions
    assert "UTC" in str(tx[S.TIMESTAMP].dtype)
    assert tx[S.AMOUNT].dtype.kind == "f"
    assert list(tx.columns) == S.TRANSACTION_COLUMNS and list(res.accounts.columns) == S.ACCOUNT_COLUMNS
    assert tx[S.TRANSACTION_STATUS].eq("COMPLETED").all()


def test_missing_file_and_bad_schema(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_pipeline(tmp_path / "nope.csv", tmp_path / "nope2.csv", tmp_path / "o")
    (tmp_path / "a.csv").write_text("foo,bar\n1,2\n")
    with pytest.raises(SchemaError):
        run_pipeline(tmp_path / "a.csv", tmp_path / "a.csv", tmp_path / "o")


def test_empty_transaction_file_is_handled(dataset_dir, tmp_path):
    header = (dataset_dir / "transactions.csv").read_text().splitlines()[0]
    (tmp_path / "t.csv").write_text(header + "\n")
    res, rep = run_pipeline(dataset_dir / "accounts.csv", tmp_path / "t.csv", tmp_path / "o")
    assert res.transactions.empty and rep["totals"]["transactions_raw_rows"] == 0


# ------------------------------------------------------------ AMLSim adapter --
def test_amlsim_standard_schema_maps_as_directed():
    acc = pd.DataFrame({"ACCOUNT_ID": ["1", "2"], "country": ["US", "US"]}, dtype=str)
    tx = pd.DataFrame({"tran_id": ["a", "b"], "orig_acct": ["1", "2"], "bene_acct": ["2", "1"],
                       "tx_type": ["TRANSFER", "WIRE"], "base_amt": ["10", "20"], "tran_timestamp": ["3", "4"]}, dtype=str)
    a, t, directed, notes = amlsim_to_canonical(acc, tx)
    assert directed and notes
    res = preprocess(a, t)
    assert len(res.transactions) == 2 and res.summary["transactions_rejected"] == 0
    assert str(res.transactions["timestamp"].iloc[0].date()) == "2000-01-04"


def test_amlsim_sample_schema_is_undirected():
    acc = pd.DataFrame({"ACCOUNT_ID": ["1", "2"]}, dtype=str)
    tx = pd.DataFrame({"ACCOUNT_ID": ["1"], "COUNTER_PARTY_ACCOUNT_NUM": ["2"], "TXN_AMOUNT_ORIG": ["5"],
                       "start": ["1"]}, dtype=str)
    _, _, directed, notes = amlsim_to_canonical(acc, tx)
    assert directed is False and any("Direction is unknown" in n for n in notes)
