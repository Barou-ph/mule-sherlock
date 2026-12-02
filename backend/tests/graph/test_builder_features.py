import math

import numpy as np
import pandas as pd
import pytest

from app.graph.builder import aggregate_edges, build_aggregate_digraph, build_transaction_graph
from app.graph.config import DetectionConfig
from app.graph.features import FEATURE_DOCS, compute_account_features
from tests.graph.helpers import accounts_for, make_accounts, make_tx


def test_multidigraph_keeps_every_parallel_transaction():
    tx = make_tx([("A", "B", 10, 0), ("A", "B", 20, 1), ("A", "B", 30, 2), ("B", "A", 5, 3)])
    g = build_transaction_graph(tx, accounts_for(tx))
    assert g.is_multigraph() and g.is_directed()
    assert g.number_of_edges() == 4
    assert g.number_of_edges("A", "B") == 3 and g.number_of_edges("B", "A") == 1
    edge = g.get_edge_data("A", "B", key="T002")
    assert edge["amount"] == 20 and edge["transaction_id"] == "T002" and edge["currency"] == "USD"
    assert edge["timestamp"] == "2026-01-01T01:00:00Z" and edge["status"] == "COMPLETED"


def test_graph_keeps_isolated_accounts_and_handles_empty():
    tx = make_tx([("A", "B", 10, 0)])
    g = build_transaction_graph(tx, make_accounts(["A", "B", "Z"]))
    assert set(g.nodes) == {"A", "B", "Z"} and g.degree("Z") == 0
    empty = build_transaction_graph(tx.iloc[0:0], make_accounts(["A"]))
    assert empty.number_of_edges() == 0 and "A" in empty


def test_aggregate_edges_collapse_parallel_transactions():
    tx = make_tx([("A", "B", 10, 0), ("A", "B", 20.5, 5), ("B", "C", 7, 6)])
    agg = aggregate_edges(tx).set_index(["source", "target"])
    assert agg.loc[("A", "B"), "count"] == 2 and agg.loc[("A", "B"), "amount"] == 30.5
    assert build_aggregate_digraph(tx).number_of_edges() == 2
    assert build_aggregate_digraph(tx, min_amount=10).number_of_edges() == 1
    assert aggregate_edges(tx.iloc[0:0]).empty


def _features(rows, directed=True, **kw):
    tx = make_tx(rows)
    return compute_account_features(accounts_for(tx, **kw), tx, directed).set_index("account_id")


def test_basic_counts_amounts_and_degrees():
    f = _features([("A", "B", 100, 0), ("A", "B", 50, 24), ("C", "B", 25, 48), ("B", "D", 120, 49)])
    b = f.loc["B"]
    assert (b.in_count, b.out_count, b.transaction_count) == (3, 1, 4)
    assert b.in_amount == 175 and b.out_amount == 120
    assert b.in_unique_counterparties == 2 and b.out_unique_counterparties == 1 and b.counterparties == 3
    assert b.in_degree == 2 and b.out_degree == 1
    assert b.flow_ratio == pytest.approx(120 / 175)
    assert b.weighted_degree == 295 and b.max_amount == 120
    assert math.isnan(f.loc["A"].flow_ratio)


def test_in_out_delay_uses_latest_prior_incoming():
    f = _features([("A", "B", 100, 0), ("B", "C", 90, 2), ("B", "C", 5, 10)])
    assert f.loc["B"].median_in_out_delay_hours == pytest.approx(6.0)  # delays 2h and 10h


def test_burstiness_regular_vs_bursty():
    regular = _features([("A", "B", 1, h) for h in range(0, 100, 10)])
    bursty = _features([("A", "B", 1, h) for h in (0, 0.01, 0.02, 0.03, 0.04, 100)])
    assert regular.loc["A"].burstiness == pytest.approx(-1.0)
    assert bursty.loc["A"].burstiness > 0.3
    assert regular.loc["A"].max_events_in_window == 1
    assert bursty.loc["A"].max_events_in_window == 5


def test_account_age_and_activity_span():
    f = _features([("A", "B", 1, 0), ("A", "B", 1, 48)], opened="2025-12-22T00:00:00Z")
    assert f.loc["A"].account_age_days == pytest.approx(10 + 2)
    assert f.loc["A"].activity_span_hours == pytest.approx(48)
    assert f.loc["A"].active_days == 2


def test_scc_size_marks_cycle_members_only():
    f = _features([("A", "B", 1, 0), ("B", "C", 1, 1), ("C", "A", 1, 2), ("C", "D", 1, 3)])
    assert f.loc[["A", "B", "C"], "in_scc_size"].tolist() == [3, 3, 3]
    assert f.loc["D", "in_scc_size"] == 1


def test_undirected_leaves_direction_features_empty_but_keeps_counts():
    f = _features([("A", "B", 100, 0), ("C", "B", 50, 1)], directed=False)
    assert f.loc["B"].transaction_count == 2 and f.loc["B"].counterparties == 2
    assert math.isnan(f.loc["B"].in_amount) and math.isnan(f.loc["B"].flow_ratio)


def test_unknown_account_rows_and_no_transactions():
    tx = make_tx([("A", "GHOST", 1, 0)])
    f = compute_account_features(make_accounts(["A", "B"]), tx, True).set_index("account_id")
    assert f.loc["A"].transaction_count == 0  # transactions with unknown accounts are ignored
    none = compute_account_features(make_accounts(["A"]), tx.iloc[0:0], True)
    assert none.loc[0, "transaction_count"] == 0 and none.loc[0, "tx_per_day"] == 0


def test_every_documented_feature_exists_and_labels_are_not_features():
    tx = make_tx([("A", "B", 1, 0)])
    cols = set(compute_account_features(accounts_for(tx), tx, True).columns)
    assert {d.name for d in FEATURE_DOCS} <= cols
    assert all(d.definition and d.relevance for d in FEATURE_DOCS)
    assert not cols & {"is_mule", "scenario_id", "scenario_type", "role"}


def test_config_from_dict_overrides_and_rejects_bad_input():
    cfg = DetectionConfig.from_dict({"fan": {"min_counterparties": 3}, "scoring": {"high_threshold": 50}})
    assert cfg.fan.min_counterparties == 3 and cfg.fan.window_hours == 72.0 and cfg.scoring.high_threshold == 50
    assert DetectionConfig.from_dict(cfg.to_dict()) == cfg
    for bad in ({"nope": 1}, {"fan": {"nope": 1}}, {"fan": {"window_hours": -1}}, {"fan": {"window_hours": "x"}}, {"fan": 3}):
        with pytest.raises(ValueError):
            DetectionConfig.from_dict(bad)
