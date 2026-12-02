import pandas as pd
import pytest

from app.graph import patterns as P
from app.graph.config import DetectionConfig, ScoringConfig
from app.graph.scoring import RISK_NOTICE, analyze, explain, network_connections, risk_level, score_account
from tests.graph.helpers import accounts_for, make_accounts, make_tx
from tests.graph.test_patterns import CYC, pass_rows, senders

CFG = DetectionConfig.from_dict({"fan": {"min_counterparties": 8}})


def f(rule, **metrics):
    return P.Finding("X", rule, "desc", metrics, ("T001",), (), 1)


def test_score_is_sum_of_rule_points_and_capped():
    s = score_account("X", [f(P.FAN_IN)], ScoringConfig())
    assert s.risk_score == 20 and s.risk_level == "LOW" and s.category == "collection"
    big = score_account("X", [f(P.RAPID_PASS_THROUGH), f(P.CIRCULAR_FLOW), f(P.BURST_ACTIVITY), f(P.FAN_IN), f(P.FAN_OUT, funded_ratio=1.0)], ScoringConfig())
    assert big.risk_score == 100 and big.risk_level == "HIGH"


def test_collect_and_forward_bonus_and_category():
    s = score_account("X", [f(P.FAN_IN), f(P.FAN_OUT, funded_ratio=1.0)], ScoringConfig())
    assert s.risk_score == 20 + 25 + 20 and s.category == "collection_distribution"
    assert [a["code"] for a in s.adjustments] == ["COLLECT_AND_FORWARD"]


def test_unfunded_fan_out_is_discounted_like_payroll():
    s = score_account("X", [f(P.FAN_OUT, funded_ratio=0.0)], ScoringConfig())
    assert s.risk_score == 10 and s.risk_level == "LOW" and "payroll" in s.rules[0].adjustment


def test_thresholds_are_configurable():
    assert risk_level(45, ScoringConfig()) == "MEDIUM"
    assert risk_level(45, ScoringConfig(medium_threshold=50)) == "LOW"
    assert risk_level(60, ScoringConfig()) == "HIGH" and risk_level(29, ScoringConfig()) == "LOW"


def test_new_account_bonus_only_when_a_pattern_exists():
    assert score_account("X", [], ScoringConfig(), account_age_days=5).risk_score == 0
    assert score_account("X", [f(P.BURST_ACTIVITY)], ScoringConfig(), account_age_days=5).risk_score == 25
    assert score_account("X", [f(P.BURST_ACTIVITY)], ScoringConfig(), account_age_days=500).risk_score == 20


def test_source_flags_add_points_and_are_listed():
    s = score_account("X", [], ScoringConfig(), source_flags=("SOURCE_FRAUD",))
    assert s.risk_score == 10 and s.category == "source_flag"


def test_analyze_end_to_end_on_known_patterns():
    tx = make_tx(senders(10) + pass_rows() + CYC)
    accounts = accounts_for(tx)
    r = analyze(accounts, tx, True, "unit", CFG)
    scored = r.scored.set_index("account_id")
    assert scored.loc["HUB", "flags"] == [P.FAN_IN] and scored.loc["HUB", "risk_level"] == "LOW"
    assert P.RAPID_PASS_THROUGH in scored.loc["MID", "flags"] and scored.loc["MID", "risk_score"] >= 35
    assert P.CIRCULAR_FLOW in scored.loc["B", "flags"] and scored.loc["B", "category"] == "circular_flow"
    assert scored.loc["S00", "flags"] == ["NO_STRONG_RULE_SIGNAL"] and scored.loc["S00", "risk_score"] == 0
    assert list(r.scored["risk_score"]) == sorted(r.scored["risk_score"], reverse=True)
    assert len(r.scored) == len(accounts) and r.scored["account_id"].is_unique
    assert not {"is_mule", "scenario_id", "role"} & set(r.scored.columns)


def test_merchant_like_hub_stays_low_and_payroll_like_hub_stays_low():
    merchant = senders(30, hub="SHOP", spacing_h=2) + [("SHOP", "SUPPLIER", 400, 100.0)]
    payroll = [("PAYROLL", f"E{i:02d}", 1500, 10 + i * 0.01) for i in range(20)]
    tx = make_tx(merchant + payroll)
    r = analyze(accounts_for(tx), tx, True, "unit", CFG).scored.set_index("account_id")
    assert r.loc["SHOP", "risk_level"] == "LOW" and r.loc["SHOP", "risk_score"] <= 25
    assert r.loc["PAYROLL", "risk_level"] == "LOW"


def test_undirected_analysis_scores_without_direction_features():
    tx = make_tx([("X", f"P{i}", 10, i) for i in range(10)])
    r = analyze(accounts_for(tx), tx, False, "amlsim", CFG)
    row = r.scored.set_index("account_id").loc["X"]
    assert P.MANY_COUNTERPARTIES in row["flags"] and row["total_inflow"] is None
    assert set(r.detection.skipped) == {P.RAPID_PASS_THROUGH, P.CIRCULAR_FLOW}


def test_analysis_is_deterministic():
    tx = make_tx(senders(10) + pass_rows() + CYC)
    a = analyze(accounts_for(tx), tx, True, "u", CFG).scored
    b = analyze(accounts_for(tx), tx.sample(frac=1, random_state=3), True, "u", CFG).scored
    pd.testing.assert_frame_equal(a.drop(columns=["flags"]), b.drop(columns=["flags"]))


def test_explanation_lists_only_triggered_rules_and_disclaims():
    tx = make_tx(CYC)
    r = analyze(accounts_for(tx), tx, True, "u", CFG)
    text = explain(r.scores["A"])
    assert "Funds return through a cycle" in text and "not proof" in text and "Burst" not in text
    clean = explain(r.scores["A"].__class__("Z", 0, "LOW", "no_pattern"))
    assert "does not mean the account is safe" in clean
    assert "not proof" in RISK_NOTICE


def test_network_connections_flag_neighbours_and_sort_by_amount():
    tx = make_tx([("A", "B", 100, 0), ("B", "A", 10, 1), ("C", "A", 500, 2), ("A", "D", 5, 3)])
    conns = network_connections(tx, "A", flagged={"C"})
    assert [c["account_id"] for c in conns] == ["C", "B", "D"]
    assert conns[0]["flagged"] is True and conns[1]["directions"] == ["incoming", "outgoing"] and conns[1]["transaction_count"] == 2
    assert network_connections(tx, "A", set(), limit=1)[0]["account_id"] == "C"


def test_outgoing_only_unfunded_burst_is_discounted_but_funded_burst_is_not():
    cash_out = f(P.BURST_ACTIVITY, outgoing_share=1.0, funded_ratio=0.0)
    assert score_account("X", [cash_out], ScoringConfig()).risk_score == 8
    funded = f(P.BURST_ACTIVITY, outgoing_share=1.0, funded_ratio=1.0)
    assert score_account("X", [funded], ScoringConfig()).risk_score == 20
    mixed = f(P.BURST_ACTIVITY, outgoing_share=0.5, funded_ratio=0.0)
    assert score_account("X", [mixed], ScoringConfig()).risk_score == 20
