import pandas as pd

from app.data import schemas as S
from app.services.graph_engine import build_network, filter_transactions
from tests.graph.test_paths import make_tx


def scored(ids, risk=None):
    risk = risk or {}
    return pd.DataFrame({
        "account_id": ids,
        "risk_score": [risk.get(a, 0) for a in ids],
        "risk_level": ["HIGH" if risk.get(a, 0) >= 70 else "LOW" for a in ids],
        "account_type": "PERSONAL", "account_status": "ACTIVE",
        "transaction_count": 1, "flags": [[] for _ in ids],
    })


ROWS = [
    ("t1", "2026-01-02 10:00", "A", "B", 100.0),
    ("t2", "2026-01-02 11:00", "A", "B", 50.0),   # parallel transfer, same pair
    ("t3", "2026-01-03 11:00", "B", "A", 20.0),   # reverse direction
    ("t4", "2026-01-04 11:00", "B", "C", 10.0),
    ("t5", "2026-01-05 11:00", "X", "Y", 10.0),   # unrelated to A
]
IDS = ["A", "B", "C", "X", "Y"]


def test_parallel_transactions_are_aggregated_not_lost():
    net = build_network(make_tx(ROWS), scored(IDS), True, focus="A")
    edge = next(e for e in net["edges"] if e["id"] == "A>B")
    assert edge["transaction_count"] == 2 and edge["amount"] == 150.0
    assert edge["first_timestamp"] == "2026-01-02T10:00:00Z" and edge["last_timestamp"] == "2026-01-02T11:00:00Z"
    assert {e["id"] for e in net["edges"]} == {"A>B", "B>A"}  # directions kept apart
    assert {n["id"] for n in net["nodes"]} == {"A", "B"}  # focus plus direct neighbours only
    assert sum(e["transaction_count"] for e in net["edges"]) == 3  # t4 (B>C) and t5 are outside the view


def test_undirected_data_merges_both_directions():
    net = build_network(make_tx(ROWS), scored(IDS), False, focus="A")
    edge = next(e for e in net["edges"] if e["id"] == "A~B")
    assert edge["transaction_count"] == 3 and edge["amount"] == 170.0


def test_focus_marked_and_neighbours_limited():
    rows = ROWS + [("t6", "2026-01-06 11:00", "A", "C", 5.0)]  # A now has two neighbours: B and C
    net = build_network(make_tx(rows), scored(IDS), True, focus="A", max_nodes=2)
    assert [n["id"] for n in net["nodes"] if n["is_focus"]] == ["A"]
    assert len(net["nodes"]) == 2 and net["truncated"] is True and net["total_candidates"] == 2
    assert {e["source"] for e in net["edges"]} | {e["target"] for e in net["edges"]} <= {n["id"] for n in net["nodes"]}
    full = build_network(make_tx(rows), scored(IDS), True, focus="A", max_nodes=10)
    assert len(full["nodes"]) == 3 and full["truncated"] is False


def test_overview_starts_from_highest_risk_accounts():
    net = build_network(make_tx(ROWS), scored(IDS, {"X": 90}), True, focus=None, seed_count=1, max_nodes=10)
    ids = {n["id"] for n in net["nodes"]}
    assert ids == {"X", "Y"} and [n["id"] for n in net["nodes"] if n["is_seed"]] == ["X"]


def test_filters_by_time_and_amount():
    tx = make_tx(ROWS)
    since = filter_transactions(tx, start=pd.Timestamp("2026-01-03", tz="UTC"))
    assert set(since[S.TRANSACTION_ID]) == {"t3", "t4", "t5"}
    until = filter_transactions(tx, end=pd.Timestamp("2026-01-02 23:59", tz="UTC"))
    assert set(until[S.TRANSACTION_ID]) == {"t1", "t2"}
    assert set(filter_transactions(tx, min_amount=50)[S.TRANSACTION_ID]) == {"t1", "t2"}
    assert set(filter_transactions(tx, max_amount=10)[S.TRANSACTION_ID]) == {"t4", "t5"}


def test_empty_view():
    net = build_network(make_tx(ROWS).iloc[0:0], scored(IDS), True, focus="A")
    assert net["nodes"] == [] and net["edges"] == []
