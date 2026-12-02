import pytest

from app.data import schemas as S
from app.graph import patterns as P
from app.graph.config import BurstConfig, CircularConfig, ClusterConfig, DetectionConfig, FanConfig, PassThroughConfig
from tests.graph.helpers import make_tx


def by_account(findings):
    return {f.account_id: f for f in findings}


# ---------------- fan-in / fan-out ---------------- #
def senders(n, hub="HUB", spacing_h=1.0, amount=50.0):
    return [(f"S{i:02d}", hub, amount, i * spacing_h) for i in range(n)]


def test_fan_in_detected_with_evidence_and_metrics():
    tx = make_tx(senders(10))
    f = by_account(P.detect_fan(tx, FanConfig(min_counterparties=8)))["HUB"]
    assert f.rule == P.FAN_IN and f.metrics["distinct_counterparties"] == 10
    assert f.metrics["window_amount"] == 500 and f.transaction_count == 10
    assert set(f.transaction_ids) == set(tx[S.TRANSACTION_ID]) and set(f.related_accounts) == {f"S{i:02d}" for i in range(10)}


def test_fan_in_needs_enough_distinct_senders_and_respects_window():
    few = make_tx(senders(7))
    assert P.detect_fan(few, FanConfig(min_counterparties=8)) == []
    slow = make_tx(senders(10, spacing_h=24))           # 10 senders but spread over 9 days
    assert P.detect_fan(slow, FanConfig(min_counterparties=8, window_hours=72)) == []
    assert P.detect_fan(slow, FanConfig(min_counterparties=8, window_hours=24 * 10))  # same data passes with a wider window


def test_window_boundary_is_inclusive():
    tx = make_tx(senders(8, spacing_h=72 / 7))           # spans exactly 72 hours
    assert P.detect_fan(tx, FanConfig(min_counterparties=8, window_hours=72))
    assert not P.detect_fan(tx, FanConfig(min_counterparties=8, window_hours=71.9))


def test_repeated_transfers_from_one_sender_are_not_fan_in():
    tx = make_tx([("ONE", "HUB", 10, h) for h in range(20)])
    assert P.detect_fan(tx, FanConfig(min_counterparties=3)) == []


def test_fan_out_reports_funding():
    funded = make_tx([("SRC", "DIST", 1000, 0)] + [("DIST", f"R{i:02d}", 100, 1 + i) for i in range(9)])
    f = by_account(P.detect_fan(funded, FanConfig(min_counterparties=8)))["DIST"]
    assert f.rule == P.FAN_OUT and f.metrics["funded_ratio"] == 1.0
    payroll = make_tx([("PAY", f"E{i:02d}", 100, i) for i in range(9)])
    g = by_account(P.detect_fan(payroll, FanConfig(min_counterparties=8)))["PAY"]
    assert g.metrics["funded_ratio"] == 0.0


def test_undirected_fan_pools_both_sides():
    tx = make_tx([("X", f"P{i}", 10, i) for i in range(5)] + [(f"Q{i}", "X", 10, 5 + i) for i in range(5)])
    found = P.detect_fan(tx, FanConfig(min_counterparties=8), directed=False)
    assert [f.rule for f in found if f.account_id == "X"] == [P.MANY_COUNTERPARTIES]
    assert P.detect_fan(tx, FanConfig(min_counterparties=8), directed=True) == []   # 5 + 5 is neither fan-in nor fan-out


# ---------------- pass-through ---------------- #
def pass_rows(delay_h=2.0, n=4, keep=0.95):
    rows = []
    for i in range(n):
        rows.append((f"S{i}", "MID", 300.0, i * 100.0))
        rows.append(("MID", f"B{i}", 300.0 * keep, i * 100.0 + delay_h))
    return rows


def test_pass_through_detected():
    f = by_account(P.detect_pass_through(make_tx(pass_rows()), PassThroughConfig()))["MID"]
    assert f.rule == P.RAPID_PASS_THROUGH and f.metrics["forward_ratio"] == pytest.approx(0.95)
    assert f.metrics["forwarding_transactions"] == 4 and f.metrics["median_delay_hours"] == pytest.approx(2.0)
    assert len(f.transaction_ids) == 8


def test_pass_through_not_flagged_when_delay_too_long_or_funds_stay():
    assert P.detect_pass_through(make_tx(pass_rows(delay_h=30)), PassThroughConfig(max_delay_hours=24)) == []
    assert P.detect_pass_through(make_tx(pass_rows(keep=0.2)), PassThroughConfig()) == []
    assert P.detect_pass_through(make_tx(pass_rows(n=2)), PassThroughConfig(min_matched_pairs=3)) == []
    small = make_tx([(f"S{i}", "MID", 20, i * 100.0) for i in range(4)] + [("MID", f"B{i}", 19, i * 100.0 + 1) for i in range(4)])
    assert P.detect_pass_through(small, PassThroughConfig(min_inflow=500)) == []


def test_pass_through_does_not_double_count_incoming_value():
    # One 100 inflow cannot justify three 100 outflows.
    tx = make_tx([("S", "MID", 100, 0), ("MID", "A", 100, 1), ("MID", "B", 100, 2), ("MID", "C", 100, 3)])
    assert P.detect_pass_through(tx, PassThroughConfig(min_inflow=50, min_matched_pairs=1, min_forward_ratio=0.5))[0].metrics["forwarded_amount"] == 100


def test_pass_through_requires_outflow_after_inflow():
    tx = make_tx([("MID", f"B{i}", 100, i) for i in range(4)] + [(f"S{i}", "MID", 100, 10 + i) for i in range(4)])
    assert P.detect_pass_through(tx, PassThroughConfig(min_inflow=50)) == []


# ---------------- circular ---------------- #
CYC = [("A", "B", 100, 0), ("B", "C", 98, 5), ("C", "A", 96, 10)]


def test_cycle_detected_for_every_member_with_evidence():
    found = P.detect_circular(make_tx(CYC), CircularConfig())[0]
    assert {f.account_id for f in found} == {"A", "B", "C"}
    f = by_account(found)["B"]
    assert f.metrics["cycle_count"] == 1 and f.metrics["shortest_cycle_length"] == 3
    assert set(f.transaction_ids) == {"T001", "T002", "T003"} and set(f.related_accounts) == {"A", "C"}
    assert f.metrics["cycles"][0]["span_hours"] == pytest.approx(10)


def test_cycle_requires_time_order_and_window():
    reversed_time = make_tx([("A", "B", 100, 10), ("B", "C", 98, 5), ("C", "A", 96, 0)])
    assert P.detect_circular(reversed_time, CircularConfig())[0] == []   # edges exist but hops are not in order
    assert P.detect_circular(make_tx(CYC), CircularConfig(window_hours=9))[0] == []
    assert P.detect_circular(make_tx(CYC), CircularConfig(window_hours=10))[0]


def test_two_account_back_and_forth_is_not_a_cycle_by_default():
    tx = make_tx([("A", "B", 50, 0), ("B", "A", 50, 1)])
    assert P.detect_circular(tx, CircularConfig())[0] == []
    assert P.detect_circular(tx, CircularConfig(min_length=2))[0]


def test_cycle_length_limit_and_no_account_revisit():
    ring = [(f"N{i}", f"N{(i + 1) % 7}", 10, i) for i in range(7)]
    assert P.detect_circular(make_tx(ring), CircularConfig(max_length=6))[0] == []
    assert P.detect_circular(make_tx(ring), CircularConfig(max_length=7))[0]
    figure8 = make_tx([("A", "B", 1, 0), ("B", "A", 1, 1), ("B", "C", 1, 2), ("C", "B", 1, 3)])
    assert P.detect_circular(figure8, CircularConfig())[0] == []        # only 2-cycles, no simple 3-cycle


def test_cycle_with_parallel_transactions_reports_once_per_node_cycle():
    tx = make_tx(CYC + [("A", "B", 100, 1), ("A", "B", 100, 2)])
    f = by_account(P.detect_circular(tx, CircularConfig())[0])["A"]
    assert f.metrics["cycle_count"] == 1


def test_cycle_budget_marks_result_truncated():
    ring = make_tx([(f"N{i}", f"N{(i + 1) % 4}", 10, i) for i in range(4)])
    found, truncated = P.detect_circular(ring, CircularConfig(max_expansions_per_start=1))
    assert truncated and found == []
    assert P.detect_circular(ring, CircularConfig())[1] is False


# ---------------- burst ---------------- #
def test_burst_detected_against_background():
    rows = [("X", f"P{i}", 10, 1000 + i * 0.02) for i in range(15)] + [("X", "Q", 10, h * 100.0) for h in range(10)]
    f = by_account(P.detect_burst(make_tx(rows), BurstConfig(min_transactions=12)))["X"]
    assert f.metrics["peak_transactions"] >= 15 and f.metrics["ratio_to_baseline"] >= 5


def test_steady_activity_is_not_a_burst():
    rows = [("X", "Y", 10, float(h)) for h in range(0, 2000, 5)]
    assert P.detect_burst(make_tx(rows), BurstConfig(min_transactions=12)) == []


# ---------------- clusters ---------------- #
def test_cluster_links_flagged_accounts_only():
    tx = make_tx([("A", "B", 1, 0), ("B", "C", 1, 1), ("D", "E", 1, 2), ("C", "Z", 1, 3)])
    flagged = {a: [P.Finding(a, P.FAN_IN, "x")] for a in "ABCDE"}
    found = P.detect_clusters(tx, flagged, ClusterConfig(min_size=3))
    assert {f.account_id for f in found} == {"A", "B", "C"}              # D-E too small, Z not flagged
    assert found[0].metrics["size"] == 3 and found[0].metrics["cluster_id"] == "CL-A"
    assert set(found[0].transaction_ids) == {"T001", "T002"}


# ---------------- evidence traceability and benign guards ---------------- #
def test_every_finding_cites_real_transactions_touching_the_account():
    rows = senders(10) + pass_rows() + CYC
    rows = [(s, d, a, h) for s, d, a, h in rows]
    tx = make_tx(rows)
    result = P.run_detectors(tx, True, DetectionConfig.from_dict({"fan": {"min_counterparties": 8}}))
    known = tx.set_index(S.TRANSACTION_ID)
    assert result.findings
    for acct, findings in result.findings.items():
        for f in findings:
            assert f.transaction_ids, f"{f.rule} for {acct} has no evidence"
            assert set(f.transaction_ids) <= set(known.index)
            if f.rule != P.SUSPICIOUS_CLUSTER:
                for tid in f.transaction_ids:
                    assert acct in (known.at[tid, S.SOURCE], known.at[tid, S.DESTINATION]) or f.rule == P.CIRCULAR_FLOW
            assert f.description


def test_run_detectors_is_deterministic():
    tx = make_tx(senders(10) + pass_rows() + CYC)
    a = P.run_detectors(tx, True)
    b = P.run_detectors(tx.sample(frac=1.0, random_state=1), True)
    assert {k: [(f.rule, f.transaction_ids) for f in v] for k, v in a.findings.items()} == \
           {k: [(f.rule, f.transaction_ids) for f in v] for k, v in b.findings.items()}


def test_undirected_skips_directional_detectors_with_reason():
    result = P.run_detectors(make_tx(CYC), False)
    assert set(result.skipped) == {P.RAPID_PASS_THROUGH, P.CIRCULAR_FLOW}
    assert all("direction" in r for r in result.skipped.values())


def test_empty_transactions_yield_nothing():
    empty = make_tx([("A", "B", 1, 0)]).iloc[0:0]
    assert P.run_detectors(empty, True).findings == {}
