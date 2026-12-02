import pandas as pd
import pytest

from app.data import schemas as S
from app.graph.paths import find_candidate_paths


def make_tx(rows):
    return pd.DataFrame(
        [{S.TRANSACTION_ID: t, S.TIMESTAMP: pd.Timestamp(ts, tz="UTC"), S.SOURCE: a, S.DESTINATION: b,
          S.AMOUNT: amt, S.CURRENCY: "USD", S.TRANSACTION_TYPE: "TRANSFER", S.TRANSACTION_CHANNEL: None,
          S.TRANSACTION_STATUS: "COMPLETED"} for t, ts, a, b, amt in rows]
    )


BASE = [
    ("t1", "2026-01-02 10:00", "A", "B", 100.0),
    ("t2", "2026-01-02 11:00", "B", "C", 95.0),
    ("t3", "2026-01-02 12:00", "C", "D", 90.0),
    ("t4", "2026-01-02 09:00", "A", "D", 50.0),
    ("t5", "2026-01-02 08:00", "B", "C", 80.0),   # earlier than t1: cannot follow it
    ("t6", "2026-01-02 11:30", "C", "B", 70.0),   # would close a cycle B->C->B
    ("t7", "2026-01-10 12:00", "C", "D", 60.0),   # far outside a 72h window
]


def ids(result):
    return [[h["transaction_id"] for h in p["hops"]] for p in result["paths"]]


def test_finds_direct_and_multi_hop_paths_in_time_order():
    res = find_candidate_paths(make_tx(BASE), "A", "D")
    assert ids(res) == [["t4"], ["t1", "t2", "t3"]]  # shortest first
    p = res["paths"][1]
    assert p["hop_count"] == 3 and p["duration_seconds"] == 7200.0
    assert p["first_amount"] == 100.0 and p["last_amount"] == 90.0 and p["bottleneck_amount"] == 90.0
    assert [h["destination_account_id"] for h in p["hops"]] == ["B", "C", "D"]


def test_hops_cannot_go_back_in_time():
    res = find_candidate_paths(make_tx(BASE), "A", "C")
    assert ids(res) == [["t1", "t2"]]  # t5 (08:00) is before t1 (10:00)


def test_time_window_excludes_late_hops():
    assert ["t1", "t2", "t7"] not in ids(find_candidate_paths(make_tx(BASE), "A", "D", window_hours=72))
    wide = find_candidate_paths(make_tx(BASE), "A", "D", window_hours=24 * 30)
    assert ["t1", "t2", "t7"] in ids(wide)
    narrow = find_candidate_paths(make_tx(BASE), "A", "D", window_hours=1.5)
    assert ids(narrow) == [["t4"]]  # the 3-hop chain spans 2h


def test_max_hops_limits_length():
    assert ids(find_candidate_paths(make_tx(BASE), "A", "D", max_hops=2)) == [["t4"]]
    assert ids(find_candidate_paths(make_tx(BASE), "A", "D", max_hops=1)) == [["t4"]]


def test_cycles_do_not_loop_or_repeat_accounts():
    rows = BASE + [("t8", "2026-01-02 13:00", "D", "A", 10.0), ("t9", "2026-01-02 14:00", "A", "B", 10.0)]
    res = find_candidate_paths(make_tx(rows), "A", "D", max_hops=6)
    for hops in ids(res):
        assert len(hops) == len(set(hops))
    for p in res["paths"]:
        accounts = [p["hops"][0]["source_account_id"]] + [h["destination_account_id"] for h in p["hops"]]
        assert len(accounts) == len(set(accounts))
    assert res["truncated"] is False


def test_multiple_transactions_between_same_pair_give_distinct_paths():
    rows = BASE + [("t10", "2026-01-02 10:30", "A", "B", 120.0)]
    res = find_candidate_paths(make_tx(rows), "A", "D")
    assert ["t1", "t2", "t3"] in ids(res) and ["t10", "t2", "t3"] in ids(res)


def test_min_amount_filters_transactions():
    res = find_candidate_paths(make_tx(BASE), "A", "D", min_amount=60)
    assert ids(res) == [["t1", "t2", "t3"]]  # t4 (50) filtered out


def test_every_hop_is_a_real_transaction_and_connected():
    tx = make_tx(BASE)
    lookup = tx.set_index(S.TRANSACTION_ID)
    for p in find_candidate_paths(tx, "A", "D")["paths"]:
        prev = None
        for h in p["hops"]:
            row = lookup.loc[h["transaction_id"]]
            assert (row[S.SOURCE], row[S.DESTINATION], row[S.AMOUNT]) == (
                h["source_account_id"], h["destination_account_id"], h["amount"])
            if prev:
                assert h["source_account_id"] == prev["destination_account_id"] and h["timestamp"] >= prev["timestamp"]
            prev = h


def test_unreachable_and_invalid_inputs():
    assert find_candidate_paths(make_tx(BASE), "D", "A")["paths"] == []
    with pytest.raises(ValueError):
        find_candidate_paths(make_tx(BASE), "A", "A")
    with pytest.raises(ValueError):
        find_candidate_paths(make_tx(BASE), "A", "B", max_hops=0)


def test_expansion_cap_reports_truncation_and_notice():
    res = find_candidate_paths(make_tx(BASE), "A", "D", max_expansions=1)
    assert res["truncated"] is True
    assert "do not show that the same funds" in res["notice"]


def test_result_is_deterministic():
    tx = make_tx(BASE)
    assert find_candidate_paths(tx, "A", "D") == find_candidate_paths(tx, "A", "D")
