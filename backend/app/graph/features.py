"""Account-level features computed from validated transactions.

All features are derived from transaction records and account attributes only.
They never read ground-truth labels, so they are safe inputs for rules and
machine learning. `FEATURE_DOCS` documents each feature and why it matters for
mule investigation; docs/graph-analytics.md renders the same table.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd

from app.data import schemas as S
from app.graph.builder import aggregate_edges, epoch_seconds
from app.graph.config import FeatureConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FeatureDoc:
    name: str
    definition: str
    relevance: str
    caveat: str = ""
    directed_only: bool = False


FEATURE_DOCS: tuple[FeatureDoc, ...] = (
    FeatureDoc("in_count", "Number of incoming transactions.", "Mule accounts often receive many small payments.", directed_only=True),
    FeatureDoc("out_count", "Number of outgoing transactions.", "Rapid cash-out shows as many outgoing transfers.", directed_only=True),
    FeatureDoc("transaction_count", "Incoming plus outgoing transactions.", "Overall activity level."),
    FeatureDoc("in_amount", "Total incoming amount.", "Scale of value entering the account.", directed_only=True),
    FeatureDoc("out_amount", "Total outgoing amount.", "Scale of value leaving the account.", directed_only=True),
    FeatureDoc("in_unique_counterparties", "Distinct accounts that paid this account.", "Collection accounts have many distinct payers.", "Legitimate merchants and landlords also have many payers.", True),
    FeatureDoc("out_unique_counterparties", "Distinct accounts this account paid.", "Distribution of funds to many recipients.", "Payroll accounts also pay many recipients.", True),
    FeatureDoc("counterparties", "Distinct accounts on either side.", "Breadth of the account's network."),
    FeatureDoc("in_degree", "Same as in_unique_counterparties (in-degree of the aggregated graph).", "Structural hub score for inflow.", directed_only=True),
    FeatureDoc("out_degree", "Same as out_unique_counterparties (out-degree of the aggregated graph).", "Structural hub score for outflow.", directed_only=True),
    FeatureDoc("weighted_degree", "Sum of the amounts on all edges touching the account.", "Value-weighted version of degree; separates busy from large.", ""),
    FeatureDoc("flow_ratio", "Outgoing amount divided by incoming amount (empty when nothing came in).", "Values near 1 mean value passes through instead of staying.", "Normal accounts that spend what they earn can also be near 1.", True),
    FeatureDoc("tx_per_day", "Transactions per day over the account's active span (at least one day).", "Sustained versus short-lived activity."),
    FeatureDoc("avg_amount", "Mean transaction amount.", "Typical size of a transfer."),
    FeatureDoc("max_amount", "Largest transaction amount.", "One large inbound followed by distribution is a classic pattern."),
    FeatureDoc("amount_cv", "Standard deviation of amounts divided by their mean.", "Uniform amounts (low value) can indicate scripted activity."),
    FeatureDoc("active_days", "Number of distinct UTC days with activity.", "Spread of activity over time."),
    FeatureDoc("activity_span_hours", "Hours between the first and last transaction.", "Short spans with many transactions are suspicious."),
    FeatureDoc("burstiness", "Goh-Barabasi burstiness (sigma - mu) / (sigma + mu) of gaps between transactions, from -1 (regular) to 1 (very bursty).", "Bursts of activity separated by silence.", "Needs at least three transactions; set to 0 otherwise."),
    FeatureDoc("max_events_in_window", "Most transactions in any window of the configured length (default 60 minutes).", "Concentrated activity.", ""),
    FeatureDoc("median_in_out_delay_hours", "Median time from the latest incoming transaction to each outgoing transaction.", "Short delays mean funds are forwarded quickly.", "Empty when the account has no incoming or no outgoing transactions.", True),
    FeatureDoc("account_age_days", "Days between account opening and its last transaction.", "Newly opened accounts with heavy activity are a common mule signal.", "Empty when the opening date is unknown."),
    FeatureDoc("pagerank", "Weighted PageRank on the aggregated account graph.", "Accounts that receive from many well-connected accounts.", "Skipped on very large graphs.", True),
    FeatureDoc("in_scc_size", "Size of the strongly connected component the account belongs to (1 when none).", "Value can only return to an account inside a component larger than 1.", "Large components form around busy hubs.", True),
)

BASE_COLUMNS = [
    "account_id", "transaction_count", "counterparties", "total_inflow", "total_outflow",
    "in_degree", "out_degree", "activity_amount",
]


def _per_account(series_map: dict[str, pd.Series], ids: pd.Index, fill: float | None = 0.0) -> pd.DataFrame:
    frame = pd.DataFrame({name: s.reindex(ids) for name, s in series_map.items()})
    return frame if fill is None else frame.fillna(fill)


def compute_account_features(
    accounts: pd.DataFrame, tx: pd.DataFrame, directed: bool, config: FeatureConfig | None = None
) -> pd.DataFrame:
    """One row per account. Direction-dependent columns are None when `directed` is False."""
    cfg = config or FeatureConfig()
    ids = pd.Index(accounts[S.ACCOUNT_ID].astype(str), name="account_id")
    out = pd.DataFrame(index=ids)
    out.index.name = "account_id"
    known = set(ids)
    tx = tx[tx[S.SOURCE].isin(known) & tx[S.DESTINATION].isin(known)]

    # Event table: every transaction seen from both accounts' point of view.
    if tx.empty:
        events = pd.DataFrame(columns=["account_id", "epoch", "amount", "direction", "counterparty"])
    else:
        sec = epoch_seconds(tx[S.TIMESTAMP])
        outgoing = pd.DataFrame({"account_id": tx[S.SOURCE].to_numpy(), "counterparty": tx[S.DESTINATION].to_numpy(),
                                 "epoch": sec.to_numpy(), "amount": tx[S.AMOUNT].to_numpy(), "direction": "out"})
        incoming = pd.DataFrame({"account_id": tx[S.DESTINATION].to_numpy(), "counterparty": tx[S.SOURCE].to_numpy(),
                                 "epoch": sec.to_numpy(), "amount": tx[S.AMOUNT].to_numpy(), "direction": "in"})
        events = pd.concat([outgoing, incoming], ignore_index=True)
        events = events.sort_values(["account_id", "epoch"], kind="mergesort").reset_index(drop=True)

    by_acct = events.groupby("account_id")
    out["transaction_count"] = by_acct.size().reindex(ids).fillna(0).astype(int)
    out["counterparties"] = events.drop_duplicates(["account_id", "counterparty"]).groupby("account_id").size().reindex(ids).fillna(0).astype(int)
    total = by_acct["amount"].sum().reindex(ids).fillna(0.0)
    out["activity_amount"] = total
    out["weighted_degree"] = total
    out["avg_amount"] = by_acct["amount"].mean().reindex(ids).fillna(0.0)
    out["max_amount"] = by_acct["amount"].max().reindex(ids).fillna(0.0)
    std = by_acct["amount"].std(ddof=0).reindex(ids).fillna(0.0)
    out["amount_cv"] = (std / out["avg_amount"].replace(0, np.nan)).fillna(0.0)

    first = by_acct["epoch"].min().reindex(ids)
    last = by_acct["epoch"].max().reindex(ids)
    span_hours = ((last - first) / 3600.0).fillna(0.0)
    out["activity_span_hours"] = span_hours
    out["tx_per_day"] = (out["transaction_count"] / np.maximum(span_hours / 24.0, 1.0)).where(out["transaction_count"] > 0, 0.0)
    day = (events["epoch"] // 86400).astype("int64") if len(events) else pd.Series(dtype="int64")
    out["active_days"] = events.assign(day=day).drop_duplicates(["account_id", "day"]).groupby("account_id").size().reindex(ids).fillna(0).astype(int)

    # Burstiness and short-window concentration (from all events of the account).
    gaps = events.groupby("account_id")["epoch"].diff()
    gap_stats = gaps.groupby(events["account_id"]).agg(["mean", "std", "count"]).reindex(ids)
    mu, sigma = gap_stats["mean"], gap_stats["std"]
    burst = ((sigma - mu) / (sigma + mu)).where((gap_stats["count"] >= 2) & ((sigma + mu) > 0))
    out["burstiness"] = burst.fillna(0.0)
    out["max_events_in_window"] = _max_events_in_window(events, ids, cfg.burst_window_minutes * 60.0)

    # Account age at last activity.
    if S.ACCOUNT_OPENED_AT in accounts.columns:
        opened = accounts.set_index(accounts[S.ACCOUNT_ID].astype(str))[S.ACCOUNT_OPENED_AT]
        opened_sec = epoch_seconds(pd.to_datetime(opened, utc=True)).reindex(ids)
        out["account_age_days"] = ((last - opened_sec) / 86400.0).clip(lower=0)
    else:
        out["account_age_days"] = np.nan

    if directed:
        _add_directed_features(out, events, ids, tx, cfg)
    else:
        for col in ("in_count", "out_count", "in_amount", "out_amount", "total_inflow", "total_outflow", "in_unique_counterparties",
                    "out_unique_counterparties", "in_degree", "out_degree", "flow_ratio", "median_in_out_delay_hours",
                    "pagerank", "in_scc_size"):
            out[col] = np.nan if col not in ("in_degree", "out_degree") else 0
    return out.reset_index()


def _add_directed_features(out: pd.DataFrame, events: pd.DataFrame, ids: pd.Index, tx: pd.DataFrame, cfg: FeatureConfig) -> None:
    inc = events[events["direction"] == "in"]
    outg = events[events["direction"] == "out"]
    out["in_count"] = inc.groupby("account_id").size().reindex(ids).fillna(0).astype(int)
    out["out_count"] = outg.groupby("account_id").size().reindex(ids).fillna(0).astype(int)
    out["in_amount"] = inc.groupby("account_id")["amount"].sum().reindex(ids).fillna(0.0)
    out["out_amount"] = outg.groupby("account_id")["amount"].sum().reindex(ids).fillna(0.0)
    out["total_inflow"] = out["in_amount"]
    out["total_outflow"] = out["out_amount"]
    out["in_unique_counterparties"] = inc.drop_duplicates(["account_id", "counterparty"]).groupby("account_id").size().reindex(ids).fillna(0).astype(int)
    out["out_unique_counterparties"] = outg.drop_duplicates(["account_id", "counterparty"]).groupby("account_id").size().reindex(ids).fillna(0).astype(int)
    out["in_degree"] = out["in_unique_counterparties"]
    out["out_degree"] = out["out_unique_counterparties"]
    out["flow_ratio"] = (out["out_amount"] / out["in_amount"].replace(0, np.nan))

    # Delay from the latest earlier incoming transaction to each outgoing transaction.
    if len(inc) and len(outg):
        left = outg[["account_id", "epoch"]].sort_values("epoch", kind="mergesort")
        right = inc[["account_id", "epoch"]].rename(columns={"epoch": "in_epoch"}).sort_values("in_epoch", kind="mergesort")
        matched = pd.merge_asof(left, right, left_on="epoch", right_on="in_epoch", by="account_id", direction="backward")
        delay_h = (matched["epoch"] - matched["in_epoch"]) / 3600.0
        out["median_in_out_delay_hours"] = delay_h.groupby(matched["account_id"]).median().reindex(ids)
    else:
        out["median_in_out_delay_hours"] = np.nan

    agg = aggregate_edges(tx)
    out["pagerank"] = np.nan
    out["in_scc_size"] = 1
    if agg.empty:
        return
    graph = nx.DiGraph()
    graph.add_weighted_edges_from(zip(agg["source"], agg["target"], agg["amount"]))
    sizes = {}
    for comp in nx.strongly_connected_components(graph):
        if len(comp) > 1:
            sizes.update(dict.fromkeys(comp, len(comp)))
    out["in_scc_size"] = pd.Series(sizes).reindex(ids).fillna(1).astype(int)
    if len(agg) <= cfg.max_edges_for_centrality:
        try:
            out["pagerank"] = pd.Series(nx.pagerank(graph, weight="weight")).reindex(ids).fillna(0.0)
        except nx.PowerIterationFailedConvergence:
            logger.warning("PageRank did not converge; pagerank feature left empty.")
    else:
        logger.info("Skipping PageRank: %d account pairs exceed the configured limit.", len(agg))


def _max_events_in_window(events: pd.DataFrame, ids: pd.Index, window_seconds: float) -> pd.Series:
    result = pd.Series(0, index=ids, dtype=int)
    if events.empty:
        return result
    for account, group in events.groupby("account_id", sort=False):
        t = group["epoch"].to_numpy()
        # For each event, count events within [t, t + window].
        counts = np.searchsorted(t, t + window_seconds, side="right") - np.arange(len(t))
        result.at[account] = int(counts.max())
    return result
