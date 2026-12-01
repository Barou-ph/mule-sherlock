import pandas as pd
import pytest

from app.data import schemas as S
from app.data.pipeline import preprocess
from app.data.validation import SchemaError, validate_accounts, validate_transactions


def acc_df(rows=None):
    rows = rows or [
        ("A1", "2020-01-01", "PERSONAL", "ACTIVE", "salaried", "US"),
        ("A2", "2021-06-01T10:00:00Z", "BUSINESS", "ACTIVE", "retail", "GB"),
        ("A3", "2019-03-03", "PERSONAL", "DORMANT", "retired", "SG"),
    ]
    return pd.DataFrame(rows, columns=S.ACCOUNT_COLUMNS, dtype=str)


def tx_df(rows):
    cols = S.TRANSACTION_COLUMNS
    return pd.DataFrame(rows, columns=cols, dtype=str)


def good_tx(tid="T1", src="A1", dst="A2", amt="100.50", ts="2026-01-02T10:00:00Z",
            cur="USD", typ="TRANSFER", chan="MOBILE", status="COMPLETED"):
    return (tid, ts, src, dst, amt, cur, typ, chan, status)


def run(rows, accounts=None):
    acc, _, _ = validate_accounts(accounts if accounts is not None else acc_df())
    return validate_transactions(tx_df(rows), acc)


def codes(issues):
    return set(issues["code"])


# ---------------------------------------------------------------- schema -----
def test_missing_required_column_raises():
    with pytest.raises(SchemaError, match="amount"):
        validate_transactions(tx_df([good_tx()]).drop(columns=["amount"]), acc_df())
    with pytest.raises(SchemaError, match="account_status"):
        validate_accounts(acc_df().drop(columns=["account_status"]))


def test_missing_optional_columns_are_added_and_noted():
    acc, _, issues = validate_accounts(acc_df().drop(columns=["country_code"]))
    assert acc["country_code"].isna().all()
    assert "OPTIONAL_COLUMN_ABSENT" in codes(issues)


def test_unknown_columns_ignored_with_warning():
    raw = acc_df().assign(surprise="x")
    acc, _, issues = validate_accounts(raw)
    assert "surprise" not in acc.columns
    assert "UNKNOWN_COLUMN_IGNORED" in codes(issues)


# -------------------------------------------------------- missing values -----
def test_missing_values_rejected_with_reason():
    rows = [good_tx("T1", amt=""), good_tx("T2", src="NULL"), good_tx("T3", ts=" "), good_tx("T4")]
    valid, excluded, rejected, issues = run(rows)
    assert list(valid["transaction_id"]) == ["T4"]
    assert set(rejected["transaction_id"]) == {"T1", "T2", "T3"}
    assert (issues[issues.code == "MISSING_REQUIRED_VALUE"]["field"].isin(["amount", "source_account_id", "timestamp"])).all()


def test_missing_account_value_rejected():
    raw = acc_df([("A1", "2020-01-01", "PERSONAL", "", "x", "US"), ("A2", "", "BUSINESS", "ACTIVE", "", "")])
    valid, rejected, issues = validate_accounts(raw)
    assert list(valid["account_id"]) == ["A2"]  # optional fields may be empty
    assert list(rejected["account_id"]) == ["A1"]


# ------------------------------------------------------------ duplicates -----
def test_duplicate_account_keeps_first():
    raw = acc_df([("A1", "2020-01-01", "PERSONAL", "ACTIVE", "", "US"),
                  ("A1", "2022-01-01", "BUSINESS", "ACTIVE", "", "US")])
    valid, rejected, issues = validate_accounts(raw)
    assert len(valid) == 1 and valid.iloc[0]["account_type"] == "PERSONAL"
    assert "DUPLICATE_ACCOUNT_ID" in codes(issues)
    assert "DUPLICATE_ACCOUNT_ID" in rejected.iloc[0]["rejection_reasons"]


def test_duplicate_transactions_exact_and_conflicting():
    rows = [good_tx("T1"), good_tx("T1"), good_tx("T1", amt="999"), good_tx("T2")]
    valid, _, rejected, issues = run(rows)
    assert list(valid["transaction_id"]) == ["T1", "T2"]
    assert valid.loc[valid.transaction_id == "T1", "amount"].iloc[0] == 100.5  # first occurrence wins
    assert len(rejected) == 2
    assert {"DUPLICATE_RECORD", "DUPLICATE_ID_CONFLICT"} <= codes(issues)


# --------------------------------------------------------------- amounts -----
@pytest.mark.parametrize(
    "bad, code",
    [("abc", "INVALID_AMOUNT_FORMAT"), ("-5", "NON_POSITIVE_AMOUNT"), ("0", "NON_POSITIVE_AMOUNT"),
     ("inf", "INVALID_AMOUNT_FORMAT"), ("1e12", "AMOUNT_TOO_LARGE")],
)
def test_invalid_amounts_rejected(bad, code):
    valid, _, rejected, issues = run([good_tx("T1", amt=bad), good_tx("T2")])
    assert list(valid["transaction_id"]) == ["T2"]
    assert code in codes(issues)
    assert len(rejected) == 1


def test_amount_rounded_to_cents():
    valid, *_ = run([good_tx(amt="10.005"), good_tx("T2", amt="1,5")][:1])
    assert valid["amount"].iloc[0] in (10.0, 10.01)


# ------------------------------------------------------- account refs -------
def test_invalid_account_references_and_self_transfer():
    rows = [good_tx("T1", src="NOPE"), good_tx("T2", dst="GHOST"), good_tx("T3", src="A1", dst="A1"), good_tx("T4")]
    valid, _, rejected, issues = run(rows)
    assert list(valid["transaction_id"]) == ["T4"]
    assert {"UNKNOWN_SOURCE_ACCOUNT", "UNKNOWN_DESTINATION_ACCOUNT", "SELF_TRANSFER"} <= codes(issues)
    assert len(rejected) == 3


def test_reference_to_rejected_account_is_rejected():
    accounts = acc_df([("A1", "2020-01-01", "PERSONAL", "BOGUS", "", ""), ("A2", "2020-01-01", "PERSONAL", "ACTIVE", "", "")])
    valid, *_ , issues = run([good_tx("T1", src="A1", dst="A2")], accounts)
    assert valid.empty and "UNKNOWN_SOURCE_ACCOUNT" in codes(issues)


# ------------------------------------------------------------ timestamps -----
def test_timestamp_normalization_to_utc():
    rows = [
        good_tx("T1", ts="2026-01-02T10:00:00+07:00"),
        good_tx("T2", ts="2026-01-02 10:00:00"),
        good_tx("T3", ts="2026-01-02T10:00:00Z"),
        good_tx("T4", ts="not a date"),
    ]
    valid, _, rejected, issues = run(rows)
    by = valid.set_index("transaction_id")["timestamp"]
    assert str(by["T1"]) == "2026-01-02 03:00:00+00:00"
    assert str(by["T2"]) == "2026-01-02 10:00:00+00:00"  # naive is interpreted as UTC
    assert str(by["T3"]) == "2026-01-02 10:00:00+00:00"
    assert str(valid["timestamp"].dtype) == "datetime64[ns, UTC]" or "UTC" in str(valid["timestamp"].dtype)
    assert list(rejected["transaction_id"]) == ["T4"] and "INVALID_TIMESTAMP" in codes(issues)


def test_output_sorted_by_time():
    rows = [good_tx("T1", ts="2026-01-03T00:00:00Z"), good_tx("T2", ts="2026-01-02T00:00:00Z")]
    valid, *_ = run(rows)
    assert list(valid["transaction_id"]) == ["T2", "T1"]


# ------------------------------------------------------ currency / enums -----
def test_currency_validation_and_case_normalization():
    valid, _, rejected, issues = run([good_tx("T1", cur="usd"), good_tx("T2", cur="XXX"), good_tx("T3", cur="US")])
    assert list(valid["currency"]) == ["USD"]
    assert len(rejected) == 2 and "INVALID_CURRENCY" in codes(issues)


def test_invalid_enums_rejected_but_invalid_channel_only_warns():
    rows = [good_tx("T1", typ="TELEPORT"), good_tx("T2", status="MAYBE"), good_tx("T3", chan="CARRIER_PIGEON")]
    valid, _, rejected, issues = run(rows)
    assert list(valid["transaction_id"]) == ["T3"] and pd.isna(valid["transaction_channel"].iloc[0])
    assert {"INVALID_TRANSACTION_TYPE", "INVALID_TRANSACTION_STATUS", "INVALID_CHANNEL"} <= codes(issues)
    assert issues.loc[issues.code == "INVALID_CHANNEL", "severity"].iloc[0] == "warning"


# ------------------------------------------------------- status filtering ---
def test_status_filter_excludes_but_retains():
    rows = [good_tx("T1"), good_tx("T2", status="FAILED"), good_tx("T3", status="reversed")]
    valid, excluded, rejected, issues = run(rows)
    assert list(valid["transaction_id"]) == ["T1"]
    assert set(excluded["transaction_id"]) == {"T2", "T3"} and rejected.empty
    assert "STATUS_FILTERED" in codes(issues)


# ------------------------------------------------------------ invariants -----
def test_nothing_silently_dropped_and_raw_untouched():
    rows = [good_tx("T1"), good_tx("T1"), good_tx("T2", amt="x"), good_tx("T3", status="FAILED"),
            good_tx("T4", src="ZZ"), good_tx("T5", ts="nope"), good_tx("T6")]
    raw_acc, raw_tx = acc_df(), tx_df(rows)
    acc_copy, tx_copy = raw_acc.copy(deep=True), raw_tx.copy(deep=True)
    res = preprocess(raw_acc, raw_tx)
    s = res.summary
    assert s["transactions_out"] + s["transactions_excluded"] + s["transactions_rejected"] == len(raw_tx)
    assert s["accounts_out"] + s["accounts_rejected"] == len(raw_acc)
    pd.testing.assert_frame_equal(raw_acc, acc_copy)
    pd.testing.assert_frame_equal(raw_tx, tx_copy)
    # every rejected row has a reason and a matching issue entry
    assert res.rejected_transactions["rejection_reasons"].str.len().gt(0).all()
    errs = res.issues[(res.issues.table == "transactions") & (res.issues.severity == "error")]
    assert set(errs["row_number"].dropna().astype(int)) >= set(res.rejected_transactions["row_number"])


def test_issue_row_numbers_are_csv_line_numbers():
    _, _, _, issues = run([good_tx("T1"), good_tx("T2", amt="bad")])
    bad = issues[issues.code == "INVALID_AMOUNT_FORMAT"].iloc[0]
    assert bad["row_number"] == 3 and bad["record_id"] == "T2"  # header is line 1


def test_transaction_before_account_opened_warns_but_keeps():
    valid, _, rejected, issues = run([good_tx("T1", ts="2010-01-01T00:00:00Z")])
    assert len(valid) == 1 and rejected.empty
    assert "TRANSACTION_BEFORE_ACCOUNT_OPENED" in codes(issues)
