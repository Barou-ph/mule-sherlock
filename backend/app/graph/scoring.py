"""Explainable risk scoring.

The score is a 0-100 **review-priority signal**. It is the sum of the points of the rules an
account triggered, plus documented context adjustments, capped at 100. It is not a probability
and not evidence of wrongdoing. Every point comes from a named rule with the transactions behind it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.data import schemas as S
from app.graph import patterns as P
from app.graph.builder import aggregate_edges
from app.graph.config import DetectionConfig, ScoringConfig
from app.graph.features import compute_account_features
from app.graph.patterns import DetectionResult, Finding, run_detectors

RISK_NOTICE = (
    "The risk score is a review-priority signal derived from transaction patterns. It is not proof of "
    "wrongdoing and does not identify who controls an account. A human analyst must review the evidence."
)

CATEGORY_LABELS = {
    "circular_flow": "Circular flow",
    "pass_through": "Rapid pass-through",
    "collection_distribution": "Collection and distribution",
    "collection": "Collection (many senders)",
    "distribution": "Distribution (many recipients)",
    "many_counterparties": "Many counterparties",
    "burst_activity": "Burst activity",
    "network_cluster": "Linked to flagged accounts",
    "source_flag": "Flagged in source data",
    "no_pattern": "No pattern triggered",
}

_WEIGHT_ATTR = {
    P.FAN_IN: "weight_fan_in", P.FAN_OUT: "weight_fan_out", P.MANY_COUNTERPARTIES: "weight_many_counterparties",
    P.RAPID_PASS_THROUGH: "weight_pass_through", P.CIRCULAR_FLOW: "weight_circular",
    P.BURST_ACTIVITY: "weight_burst", P.SUSPICIOUS_CLUSTER: "weight_cluster",
}


@dataclass(frozen=True)
class RuleHit:
    code: str
    title: str
    points: float
    description: str
    metrics: dict[str, Any]
    transaction_ids: tuple[str, ...]
    related_accounts: tuple[str, ...]
    transaction_count: int
    evidence_truncated: bool
    adjustment: str = ""


@dataclass
class AccountScore:
    account_id: str
    risk_score: float
    risk_level: str
    category: str
    rules: list[RuleHit] = field(default_factory=list)
    adjustments: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Everything one analysis run produced. Frames are read-only; `scored` has one row per account."""

    scored: pd.DataFrame
    features: pd.DataFrame
    detection: DetectionResult
    scores: dict[str, AccountScore]
    config: DetectionConfig
    directed: bool
    source: str
    #: Machine-learning scores indexed by account id, or None when no model is available. Set by the service layer.
    ml: pd.DataFrame | None = None
    ml_unavailable_reason: str | None = None


def risk_level(score: float, cfg: ScoringConfig) -> str:
    return "HIGH" if score >= cfg.high_threshold else "MEDIUM" if score >= cfg.medium_threshold else "LOW"


def _category(codes: set[str], source_flagged: bool) -> str:
    if P.CIRCULAR_FLOW in codes:
        return "circular_flow"
    if P.RAPID_PASS_THROUGH in codes:
        return "pass_through"
    if P.FAN_IN in codes and P.FAN_OUT in codes:
        return "collection_distribution"
    if P.FAN_IN in codes:
        return "collection"
    if P.FAN_OUT in codes:
        return "distribution"
    if P.MANY_COUNTERPARTIES in codes:
        return "many_counterparties"
    if P.BURST_ACTIVITY in codes:
        return "burst_activity"
    if P.SUSPICIOUS_CLUSTER in codes:
        return "network_cluster"
    return "source_flag" if source_flagged else "no_pattern"


def score_account(
    account_id: str, findings: list[Finding], cfg: ScoringConfig, *,
    account_age_days: float | None = None, source_flags: tuple[str, ...] = (),
) -> AccountScore:
    hits: list[RuleHit] = []
    adjustments: list[dict[str, Any]] = []
    total = 0.0
    codes = {f.rule for f in findings}
    for f in sorted(findings, key=lambda x: x.rule):
        points = float(getattr(cfg, _WEIGHT_ATTR[f.rule]))
        note = ""
        if f.rule == P.FAN_OUT and float(f.metrics.get("funded_ratio", 1.0)) < cfg.unfunded_ratio_threshold:
            points *= cfg.unfunded_fan_out_factor
            note = "Reduced: the outgoing payments were not funded by recent incoming value (payroll-like)."
        if f.rule == P.BURST_ACTIVITY and float(f.metrics.get("outgoing_share", 0.0)) >= 1.0 \
                and float(f.metrics.get("funded_ratio", 1.0)) < cfg.unfunded_ratio_threshold:
            points *= cfg.unfunded_fan_out_factor
            note = "Reduced: every payment in the burst was outgoing and none was funded by recent incoming value (batch payout)."
        total += points
        hits.append(RuleHit(f.rule, P.RULE_TITLES[f.rule], round(points, 2), f.description, f.metrics, f.transaction_ids,
                            f.related_accounts, f.transaction_count, f.evidence_truncated, note))
    if P.FAN_IN in codes and (P.FAN_OUT in codes or P.RAPID_PASS_THROUGH in codes):
        total += cfg.bonus_collect_and_forward
        adjustments.append({"code": "COLLECT_AND_FORWARD", "points": cfg.bonus_collect_and_forward,
                            "description": "Many senders and onward movement of value in the same account."})
    if findings and account_age_days is not None and account_age_days < cfg.new_account_days:
        total += cfg.bonus_new_account
        adjustments.append({"code": "NEW_ACCOUNT", "points": cfg.bonus_new_account,
                            "description": f"Account was opened less than {cfg.new_account_days:g} days before its last transaction."})
    for flag in source_flags:
        total += cfg.weight_source_flag
        adjustments.append({"code": flag, "points": cfg.weight_source_flag, "description": "Flag carried in the source dataset."})
    score = float(round(min(100.0, total)))
    return AccountScore(account_id, score, risk_level(score, cfg), _category(codes, bool(source_flags)), hits, adjustments)


def analyze(accounts: pd.DataFrame, tx: pd.DataFrame, directed: bool, source: str,
            config: DetectionConfig | None = None) -> AnalysisResult:
    """Compute features, run detectors and score every account."""
    cfg = config or DetectionConfig()
    features = compute_account_features(accounts, tx, directed, cfg.features)
    detection = run_detectors(tx, directed, cfg)
    feat_idx = features.set_index("account_id")
    ids = accounts[S.ACCOUNT_ID].astype(str).tolist()
    susp = accounts["source_suspicious"].tolist() if "source_suspicious" in accounts else [False] * len(ids)
    fraud = accounts["source_fraud"].tolist() if "source_fraud" in accounts else [False] * len(ids)
    scores: dict[str, AccountScore] = {}
    for acct, s_flag, f_flag in zip(ids, susp, fraud):
        age = feat_idx.at[acct, "account_age_days"] if acct in feat_idx.index else None
        age = None if age is None or pd.isna(age) else float(age)
        src_flags = tuple(c for c, on in (("SOURCE_SUSPICIOUS", bool(s_flag)), ("SOURCE_FRAUD", bool(f_flag))) if on)
        scores[acct] = score_account(acct, detection.findings.get(acct, []), cfg.scoring, account_age_days=age, source_flags=src_flags)

    scored = accounts.merge(features[P_BASE], on="account_id", how="left")
    scored["risk_score"] = scored["account_id"].map(lambda a: scores[str(a)].risk_score)
    scored["risk_level"] = scored["account_id"].map(lambda a: scores[str(a)].risk_level)
    scored["category"] = scored["account_id"].map(lambda a: scores[str(a)].category)
    scored["flags"] = scored["account_id"].map(
        lambda a: [h.code for h in scores[str(a)].rules] + [x["code"] for x in scores[str(a)].adjustments if x["code"].startswith("SOURCE_")]
        or ["NO_STRONG_RULE_SIGNAL"]
    )
    if not directed:
        scored["total_inflow"] = pd.Series([None] * len(scored), dtype=object, index=scored.index)
        scored["total_outflow"] = pd.Series([None] * len(scored), dtype=object, index=scored.index)
    scored["data_source"] = source
    scored = scored.sort_values(["risk_score", "transaction_count", "account_id"], ascending=[False, False, True], kind="mergesort").reset_index(drop=True)
    return AnalysisResult(scored, features, detection, scores, cfg, directed, source)


P_BASE = ["account_id", "transaction_count", "counterparties", "total_inflow", "total_outflow", "in_degree", "out_degree", "activity_amount"]


def network_connections(tx: pd.DataFrame, account_id: str, flagged: set[str], limit: int = 10) -> list[dict[str, Any]]:
    """The account's largest direct counterparties with transaction totals, marking those that are flagged."""
    agg = aggregate_edges(tx[(tx[S.SOURCE] == account_id) | (tx[S.DESTINATION] == account_id)])
    rows: dict[str, dict[str, Any]] = {}
    for r in agg.itertuples(index=False):
        other, direction = (r.target, "outgoing") if r.source == account_id else (r.source, "incoming")
        entry = rows.setdefault(other, {"account_id": other, "transaction_count": 0, "total_amount": 0.0, "directions": set(), "flagged": other in flagged})
        entry["transaction_count"] += int(r.count)
        entry["total_amount"] = round(entry["total_amount"] + float(r.amount), 2)
        entry["directions"].add(direction)
    out = sorted(rows.values(), key=lambda e: (-e["total_amount"], e["account_id"]))[:limit]
    for e in out:
        e["directions"] = sorted(e["directions"])
    return out


def explain(score: AccountScore) -> str:
    """Deterministic plain-language explanation built only from the triggered rules."""
    if not score.rules and not score.adjustments:
        return (f"No pattern rule was triggered, so the review-priority score is {score.risk_score:g} ({score.risk_level}). "
                "That does not mean the account is safe; it means none of the configured patterns matched.")
    lines = [f"Review-priority score {score.risk_score:g} of 100 ({score.risk_level}); typology: {CATEGORY_LABELS[score.category]}."]
    for h in score.rules:
        lines.append(f"- {h.title} (+{h.points:g}): {h.description}" + (f" {h.adjustment}" if h.adjustment else ""))
    for a in score.adjustments:
        lines.append(f"- {a['code']} (+{a['points']:g}): {a['description']}")
    lines.append("This is a prompt for human review, not proof of wrongdoing.")
    return "\n".join(lines)
