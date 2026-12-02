"""Pattern detectors. Each one is a pure function of validated transactions and a config.

Every detector returns `Finding` objects that carry the transaction ids that
triggered them, so any flag can be traced back to concrete records. A finding
says "this account matches this *pattern*", which is a prompt for human review.
It does not say that the activity is illegal.

Detectors:
    detect_fan            fan-in / fan-out (many distinct counterparties within a window)
    detect_pass_through   incoming value forwarded again within a short delay
    detect_circular       time-respecting cycles of 3 or more accounts
    detect_burst          unusually many transactions in a short window
    detect_clusters       connected groups of already-flagged accounts

Rule codes are stable identifiers used by the API, scoring and reports.
"""
from __future__ import annotations

import logging
from bisect import bisect_left, bisect_right
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any, Iterable

import networkx as nx
import numpy as np
import pandas as pd

from app.data import schemas as S
from app.graph.builder import build_aggregate_digraph, epoch_seconds
from app.graph.config import (
    BurstConfig, CircularConfig, ClusterConfig, DetectionConfig, FanConfig, PassThroughConfig,
)

logger = logging.getLogger(__name__)

FAN_IN = "FAN_IN"
FAN_OUT = "FAN_OUT"
MANY_COUNTERPARTIES = "MANY_COUNTERPARTIES"  # direction unknown: fan-in and fan-out cannot be told apart
RAPID_PASS_THROUGH = "RAPID_PASS_THROUGH"
CIRCULAR_FLOW = "CIRCULAR_FLOW"
BURST_ACTIVITY = "BURST_ACTIVITY"
SUSPICIOUS_CLUSTER = "SUSPICIOUS_CLUSTER"

RULE_TITLES = {
    FAN_IN: "Many senders in a short window",
    FAN_OUT: "Many recipients in a short window",
    MANY_COUNTERPARTIES: "Many counterparties in a short window",
    RAPID_PASS_THROUGH: "Incoming funds forwarded quickly",
    CIRCULAR_FLOW: "Funds return through a cycle of accounts",
    BURST_ACTIVITY: "Burst of transactions",
    SUSPICIOUS_CLUSTER: "Linked group of flagged accounts",
}

#: Evidence lists are capped so one hub cannot produce a megabyte-sized response.
MAX_EVIDENCE_TX = 200


@dataclass(frozen=True)
class Finding:
    account_id: str
    rule: str
    description: str
    metrics: dict[str, Any] = field(default_factory=dict)
    transaction_ids: tuple[str, ...] = ()
    related_accounts: tuple[str, ...] = ()
    #: Total transactions behind the finding (may exceed len(transaction_ids)).
    transaction_count: int = 0
    evidence_truncated: bool = False


@dataclass
class DetectionResult:
    findings: dict[str, list[Finding]] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)
    truncated: dict[str, bool] = field(default_factory=dict)

    def add(self, finding: Finding) -> None:
        self.findings.setdefault(finding.account_id, []).append(finding)

    def count_by_rule(self) -> dict[str, int]:
        counts: Counter[str] = Counter(f.rule for fs in self.findings.values() for f in fs)
        return dict(sorted(counts.items()))


def _cap(ids: Iterable[str]) -> tuple[tuple[str, ...], bool]:
    ids = list(ids)
    return tuple(ids[:MAX_EVIDENCE_TX]), len(ids) > MAX_EVIDENCE_TX


def _prepare(tx: pd.DataFrame) -> pd.DataFrame:
    """Add a numeric `_t` column (epoch seconds) and sort deterministically."""
    out = tx[[S.TRANSACTION_ID, S.SOURCE, S.DESTINATION, S.AMOUNT, S.TIMESTAMP]].copy()
    out["_t"] = epoch_seconds(out[S.TIMESTAMP])
    return out.sort_values(["_t", S.TRANSACTION_ID], kind="mergesort").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Fan-in / fan-out
# --------------------------------------------------------------------------- #
def detect_fan(tx: pd.DataFrame, cfg: FanConfig, directed: bool = True) -> list[Finding]:
    """Accounts that exchange value with many distinct counterparties inside one window.

    Fan-in counts distinct senders to an account, fan-out distinct recipients. When the
    direction is unknown both sides are pooled and the rule is MANY_COUNTERPARTIES.
    Fan-out additionally reports `funded_ratio`: how much of the window's outflow was
    covered by incoming value in the lookback period, which separates distribution of
    received funds from ordinary payers such as payroll.
    """
    if tx.empty:
        return []
    frame = _prepare(tx)
    window = cfg.window_hours * 3600.0
    findings: list[Finding] = []
    if directed:
        inflow = frame.rename(columns={S.DESTINATION: "_acct", S.SOURCE: "_cp"})
        outflow = frame.rename(columns={S.SOURCE: "_acct", S.DESTINATION: "_cp"})
        findings += _fan_side(inflow, FAN_IN, window, cfg, funding=None)
        findings += _fan_side(outflow, FAN_OUT, window, cfg, funding=inflow)
    else:
        a = frame.rename(columns={S.DESTINATION: "_acct", S.SOURCE: "_cp"})
        b = frame.rename(columns={S.SOURCE: "_acct", S.DESTINATION: "_cp"})
        both = pd.concat([a, b], ignore_index=True).sort_values(["_t", S.TRANSACTION_ID], kind="mergesort")
        findings += _fan_side(both, MANY_COUNTERPARTIES, window, cfg, funding=None)
    return findings


def _fan_side(side: pd.DataFrame, rule: str, window: float, cfg: FanConfig, funding: pd.DataFrame | None) -> list[Finding]:
    distinct = side.groupby("_acct")["_cp"].nunique()
    candidates = distinct[distinct >= cfg.min_counterparties].index
    if len(candidates) == 0:
        return []
    funding_groups = dict(tuple(funding[funding["_acct"].isin(candidates)].groupby("_acct"))) if funding is not None else {}
    out: list[Finding] = []
    for acct, grp in side[side["_acct"].isin(candidates)].groupby("_acct", sort=True):
        t = grp["_t"].to_numpy()
        cp = grp["_cp"].to_numpy()
        counts: Counter[str] = Counter()
        best = (0, 0, -1)  # distinct, i, j
        i = 0
        for j in range(len(t)):
            counts[cp[j]] += 1
            while t[j] - t[i] > window:
                counts[cp[i]] -= 1
                if counts[cp[i]] == 0:
                    del counts[cp[i]]
                i += 1
            if len(counts) > best[0]:
                best = (len(counts), i, j)
        n_distinct, i, j = best
        if n_distinct < cfg.min_counterparties:
            continue
        win = grp.iloc[i : j + 1]
        ids, truncated = _cap(win[S.TRANSACTION_ID])
        amount = float(win[S.AMOUNT].sum())
        metrics: dict[str, Any] = {
            "distinct_counterparties": int(n_distinct),
            "transactions_in_window": int(len(win)),
            "window_amount": round(amount, 2),
            "window_start": win[S.TIMESTAMP].iloc[0].isoformat(),
            "window_end": win[S.TIMESTAMP].iloc[-1].isoformat(),
            "window_hours": cfg.window_hours,
        }
        who = {"FAN_IN": "senders", "FAN_OUT": "recipients"}.get(rule, "counterparties")
        text = f"{n_distinct} distinct {who} across {len(win)} transactions within {cfg.window_hours:g} hours (total {amount:,.2f})."
        if rule == FAN_OUT:
            fgrp = funding_groups.get(acct)
            funded = 0.0
            if fgrp is not None:
                lo = t[i] - cfg.funding_lookback_hours * 3600.0
                m = (fgrp["_t"] >= lo) & (fgrp["_t"] <= t[j])
                funded = float(fgrp.loc[m, S.AMOUNT].sum())
            ratio = min(1.0, funded / amount) if amount > 0 else 0.0
            metrics["funded_ratio"] = round(ratio, 3)
            text += f" {ratio:.0%} of that amount was received in the preceding {cfg.funding_lookback_hours:g} hours."
        related = tuple(sorted(set(win["_cp"])))[:MAX_EVIDENCE_TX]
        out.append(Finding(acct, rule, text, metrics, ids, related, int(len(win)), truncated))
    return out


# --------------------------------------------------------------------------- #
# Rapid pass-through
# --------------------------------------------------------------------------- #
def detect_pass_through(tx: pd.DataFrame, cfg: PassThroughConfig) -> list[Finding]:
    """Incoming value that leaves again within `max_delay_hours`.

    For each account, outgoing transactions consume earlier incoming value first-in-first-out.
    The forwarded amount is how much of the total inflow was matched this way. FIFO is a
    modelling choice: money is fungible, so this shows timing consistent with pass-through,
    not that specific funds moved.
    """
    if tx.empty:
        return []
    frame = _prepare(tx)
    sources, dests = set(frame[S.SOURCE]), set(frame[S.DESTINATION])
    both = sorted(sources & dests)
    if not both:
        return []
    max_delay = cfg.max_delay_hours * 3600.0
    inc = {k: g for k, g in frame[frame[S.DESTINATION].isin(both)].groupby(S.DESTINATION)}
    outg = {k: g for k, g in frame[frame[S.SOURCE].isin(both)].groupby(S.SOURCE)}
    findings: list[Finding] = []
    for acct in both:
        gi, go = inc[acct], outg[acct]
        in_total = float(gi[S.AMOUNT].sum())
        if in_total < cfg.min_inflow:
            continue
        events = [(t, 0, tid, amt, cp) for t, tid, amt, cp in zip(gi["_t"], gi[S.TRANSACTION_ID], gi[S.AMOUNT], gi[S.SOURCE])]
        events += [(t, 1, tid, amt, cp) for t, tid, amt, cp in zip(go["_t"], go[S.TRANSACTION_ID], go[S.AMOUNT], go[S.DESTINATION])]
        events.sort(key=lambda e: (e[0], e[1], e[2]))  # incoming first on equal timestamps
        queue: deque[list] = deque()  # [time, remaining, tid]
        forwarded, delays, ids, matched_out = 0.0, [], [], set()
        counterparts: set[str] = set()
        in_cp = {tid: cp for t, k, tid, amt, cp in events if k == 0}
        for t, kind, tid, amt, cp in events:
            if kind == 0:
                queue.append([t, amt, tid])
                continue
            while queue and t - queue[0][0] > max_delay:
                queue.popleft()
            need = amt
            while need > 1e-9 and queue:
                head = queue[0]
                take = min(need, head[1])
                forwarded += take
                delays.append((t - head[0]) / 3600.0)
                ids.extend([head[2], tid])
                matched_out.add(tid)
                counterparts.update((cp, in_cp[head[2]]))
                head[1] -= take
                need -= take
                if head[1] <= 1e-9:
                    queue.popleft()
        ratio = forwarded / in_total
        if ratio < cfg.min_forward_ratio or len(matched_out) < cfg.min_matched_pairs:
            continue
        uniq = list(dict.fromkeys(ids))
        capped, truncated = _cap(uniq)
        median_delay = float(np.median(delays))
        metrics = {
            "total_inflow": round(in_total, 2), "forwarded_amount": round(forwarded, 2),
            "forward_ratio": round(ratio, 3), "forwarding_transactions": len(matched_out),
            "median_delay_hours": round(median_delay, 2), "max_delay_hours": cfg.max_delay_hours,
        }
        text = (f"{ratio:.0%} of incoming value ({forwarded:,.2f} of {in_total:,.2f}) left within {cfg.max_delay_hours:g} hours "
                f"across {len(matched_out)} outgoing transactions; median delay {median_delay:.1f} hours.")
        findings.append(Finding(acct, RAPID_PASS_THROUGH, text, metrics, capped, tuple(sorted(counterparts - {acct}))[:MAX_EVIDENCE_TX],
                                len(uniq), truncated))
    return findings


# --------------------------------------------------------------------------- #
# Circular flow
# --------------------------------------------------------------------------- #
def detect_circular(tx: pd.DataFrame, cfg: CircularConfig) -> tuple[list[Finding], bool]:
    """Time-respecting cycles: A -> B -> ... -> A where each hop happens after the previous one.

    Search starts from each account and only visits accounts that sort after it, so every cycle
    is found once, from its smallest account id. Accounts are not revisited. The whole cycle must
    fit `window_hours`. The search is bounded per start account; the second return value is True
    when a budget was hit, meaning some cycles may be missing.
    """
    if tx.empty:
        return [], False
    frame = _prepare(tx)
    if cfg.min_amount > 0:
        frame = frame[frame[S.AMOUNT] >= cfg.min_amount]
    frame = frame[frame[S.SOURCE] != frame[S.DESTINATION]]
    if frame.empty:
        return [], False
    agg = build_aggregate_digraph(frame)
    comp_of: dict[str, int] = {}
    for idx, comp in enumerate(nx.strongly_connected_components(agg)):
        if len(comp) >= 2:
            comp_of.update(dict.fromkeys(comp, idx))
    if not comp_of:
        return [], False
    frame = frame[frame[S.SOURCE].isin(comp_of) & frame[S.DESTINATION].isin(comp_of)]
    index: dict[str, tuple[list[float], list[str], list[str], list[float]]] = {}
    for src, grp in frame.groupby(S.SOURCE, sort=False):
        index[src] = (grp["_t"].tolist(), grp[S.DESTINATION].tolist(), grp[S.TRANSACTION_ID].tolist(), grp[S.AMOUNT].tolist())

    window = cfg.window_hours * 3600.0
    cycles: list[tuple[list[str], list[str], list[float]]] = []
    truncated = False

    for start in sorted(index):
        budget = [cfg.max_expansions_per_start]
        seen: set[tuple[str, ...]] = set()

        def extend(node: str, t_prev: float, t_limit: float, nodes: list[str], tids: list[str], times: list[float]) -> None:
            ep, dst, tid, _ = index.get(node, ([], [], [], []))
            lo, hi = bisect_left(ep, t_prev), bisect_right(ep, t_limit)
            for k in range(lo, hi):
                if budget[0] <= 0 or len(cycles) >= cfg.max_cycles:
                    return
                budget[0] -= 1
                d = dst[k]
                if d == start:
                    if len(nodes) >= cfg.min_length and tuple(nodes) not in seen:
                        seen.add(tuple(nodes))
                        cycles.append((nodes + [start], tids + [tid[k]], times + [ep[k]]))
                elif d > start and d not in nodes and len(nodes) + 1 <= cfg.max_length and comp_of.get(d) == comp_of[start]:
                    extend(d, ep[k], t_limit, nodes + [d], tids + [tid[k]], times + [ep[k]])

        ep0, dst0, tid0, _ = index[start]
        for k in range(len(ep0)):
            if budget[0] <= 0 or len(cycles) >= cfg.max_cycles:
                break
            d = dst0[k]
            if d > start and comp_of.get(d) == comp_of[start]:
                extend(d, ep0[k], ep0[k] + window, [start, d], [tid0[k]], [ep0[k]])
        if budget[0] <= 0:
            truncated = True
        if len(cycles) >= cfg.max_cycles:
            truncated = True
            break

    per_account: dict[str, list[tuple[list[str], list[str], float]]] = {}
    for nodes, tids, times in cycles:
        span_h = (max(times) - min(times)) / 3600.0
        for acct in nodes[:-1]:
            per_account.setdefault(acct, []).append((nodes[:-1], tids, span_h))
    findings = []
    for acct in sorted(per_account):
        items = per_account[acct]
        ids = list(dict.fromkeys(t for _, tids, _ in items for t in tids))
        capped, trunc = _cap(ids)
        related = sorted({n for nodes, _, _ in items for n in nodes} - {acct})
        shortest = min(len(n) for n, _, _ in items)
        metrics = {
            "cycle_count": len(items), "shortest_cycle_length": shortest,
            "cycles": [{"accounts": n, "transaction_ids": t, "span_hours": round(s, 2)} for n, t, s in items[:5]],
            "window_hours": cfg.window_hours,
        }
        text = (f"Part of {len(items)} time-respecting cycle(s) through {shortest} or more accounts, each completed within "
                f"{cfg.window_hours:g} hours.")
        findings.append(Finding(acct, CIRCULAR_FLOW, text, metrics, capped, tuple(related)[:MAX_EVIDENCE_TX], len(ids), trunc))
    return findings, truncated


# --------------------------------------------------------------------------- #
# Burst
# --------------------------------------------------------------------------- #
def detect_burst(tx: pd.DataFrame, cfg: BurstConfig) -> list[Finding]:
    """Many transactions (either direction) inside a short window, relative to the account's own average rate.

    The baseline is the number of transactions the account would have in a window if its
    activity were spread evenly over the whole dataset period.
    """
    if tx.empty:
        return []
    frame = _prepare(tx)
    window = cfg.window_minutes * 60.0
    period = max(float(frame["_t"].max() - frame["_t"].min()), window)
    a = frame.assign(_acct=frame[S.DESTINATION], _cp=frame[S.SOURCE], _dir="in")
    b = frame.assign(_acct=frame[S.SOURCE], _cp=frame[S.DESTINATION], _dir="out")
    events = pd.concat([a, b], ignore_index=True).sort_values(["_t", S.TRANSACTION_ID], kind="mergesort")
    sizes = events.groupby("_acct").size()
    candidates = sizes[sizes >= cfg.min_transactions].index
    out: list[Finding] = []
    # One groupby pass; filtering the whole table once per account is quadratic on large datasets.
    for acct, grp in events[events["_acct"].isin(candidates)].groupby("_acct", sort=True):
        t = grp["_t"].to_numpy()
        counts = np.searchsorted(t, t + window, side="right") - np.arange(len(t))
        i = int(counts.argmax())
        peak = int(counts[i])
        baseline = max(len(t) * window / period, 1.0)
        ratio = peak / baseline
        if peak < cfg.min_transactions or ratio < cfg.min_ratio_to_baseline:
            continue
        win = grp.iloc[i : i + peak]
        ids, truncated = _cap(win[S.TRANSACTION_ID])
        outgoing_share = float((win["_dir"] == "out").mean())
        win_amount = float(win[S.AMOUNT].sum())
        lo, hi = float(win["_t"].iloc[0]) - cfg.funding_lookback_hours * 3600.0, float(win["_t"].iloc[-1])
        funded = float(grp.loc[(grp["_dir"] == "in") & (grp["_t"] >= lo) & (grp["_t"] <= hi), S.AMOUNT].sum())
        metrics = {
            "outgoing_share": round(outgoing_share, 3),
            "funded_ratio": round(min(1.0, funded / win_amount), 3) if win_amount > 0 else 0.0,
            "peak_transactions": peak, "window_minutes": cfg.window_minutes,
            "baseline_per_window": round(baseline, 3), "ratio_to_baseline": round(ratio, 1),
            "window_start": win[S.TIMESTAMP].iloc[0].isoformat(), "window_amount": round(win_amount, 2),
        }
        text = (f"{peak} transactions within {cfg.window_minutes:g} minutes, {ratio:.1f} times this account's average rate "
                f"for a window of that length.")
        out.append(Finding(acct, BURST_ACTIVITY, text, metrics, ids, tuple(sorted(set(win["_cp"])))[:MAX_EVIDENCE_TX], peak, truncated))
    return out


# --------------------------------------------------------------------------- #
# Clusters
# --------------------------------------------------------------------------- #
def detect_clusters(tx: pd.DataFrame, flagged: dict[str, list[Finding]], cfg: ClusterConfig) -> list[Finding]:
    """Connected groups (ignoring direction) of at least `min_size` accounts that were each flagged by another rule.

    Links are direct transfers between flagged accounts only. Unflagged intermediaries do not
    join groups, so a cluster is a conservative core, not the full extent of a network.
    """
    members = {a for a, fs in flagged.items() if any(f.rule != SUSPICIOUS_CLUSTER for f in fs)}
    if len(members) < cfg.min_size or tx.empty:
        return []
    link = tx[tx[S.SOURCE].isin(members) & tx[S.DESTINATION].isin(members) & (tx[S.SOURCE] != tx[S.DESTINATION])]
    if link.empty:
        return []
    graph = nx.Graph()
    graph.add_edges_from(zip(link[S.SOURCE], link[S.DESTINATION]))
    out: list[Finding] = []
    for comp in sorted((sorted(c) for c in nx.connected_components(graph) if len(c) >= cfg.min_size), key=lambda c: c[0]):
        cset = set(comp)
        internal = link[link[S.SOURCE].isin(cset) & link[S.DESTINATION].isin(cset)]
        ids, truncated = _cap(internal.sort_values([S.TIMESTAMP, S.TRANSACTION_ID])[S.TRANSACTION_ID])
        rules = sorted({f.rule for a in comp for f in flagged[a]})
        cluster_id = f"CL-{comp[0]}"
        for acct in comp:
            metrics = {
                "cluster_id": cluster_id, "size": len(comp), "members": comp[: cfg.max_reported_members],
                "internal_transactions": int(len(internal)), "internal_amount": round(float(internal[S.AMOUNT].sum()), 2),
                "rules_present": rules,
            }
            text = (f"Directly linked to {len(comp) - 1} other flagged account(s) ({len(internal)} transactions among them). "
                    f"Rules in the group: {', '.join(rules)}.")
            out.append(Finding(acct, SUSPICIOUS_CLUSTER, text, metrics, ids, tuple(a for a in comp if a != acct)[: cfg.max_reported_members],
                               int(len(internal)), truncated))
    return out


# --------------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------------- #
def run_detectors(tx: pd.DataFrame, directed: bool, config: DetectionConfig | None = None) -> DetectionResult:
    """Run every applicable detector. Detectors that need direction are skipped, with a reason, when it is unknown."""
    cfg = config or DetectionConfig()
    result = DetectionResult()
    for f in detect_fan(tx, cfg.fan, directed):
        result.add(f)
    for f in detect_burst(tx, cfg.burst):
        result.add(f)
    if directed:
        for f in detect_pass_through(tx, cfg.pass_through):
            result.add(f)
        cycles, truncated = detect_circular(tx, cfg.circular)
        for f in cycles:
            result.add(f)
        result.truncated["circular"] = truncated
        if truncated:
            logger.warning("Circular-flow search hit its budget; some cycles may be missing.")
    else:
        reason = "Transaction direction is unknown in this dataset, so this detector cannot run."
        result.skipped[RAPID_PASS_THROUGH] = reason
        result.skipped[CIRCULAR_FLOW] = reason
    for f in detect_clusters(tx, result.findings, cfg.cluster):
        result.add(f)
    return result
