"""Transaction graph construction.

Two representations are built from the same validated transactions:

* `build_transaction_graph` returns a `networkx.MultiDiGraph` with one edge per
  transaction (key = transaction id), so repeated transfers between the same two
  accounts are all preserved together with their ids, amounts and timestamps.
* `aggregate_edges` / `build_aggregate_digraph` collapse parallel transactions
  into one weighted edge. Algorithms that only care about structure (cycles,
  components, centrality) use this smaller graph.
"""
from __future__ import annotations

import networkx as nx
import pandas as pd

from app.data import schemas as S

EPOCH = pd.Timestamp("1970-01-01", tz="UTC")


def epoch_seconds(timestamps: pd.Series) -> pd.Series:
    """Seconds since the Unix epoch as float, independent of the datetime resolution pandas chose."""
    return (timestamps - EPOCH).dt.total_seconds()


def build_transaction_graph(tx: pd.DataFrame, accounts: pd.DataFrame | None = None) -> nx.MultiDiGraph:
    """Directed multigraph: nodes are accounts, edges are individual transactions.

    Edge attributes: transaction_id, amount, timestamp (ISO UTC string), epoch (float seconds),
    currency, status. Accounts without transactions are kept as isolated nodes when `accounts` is given.
    """
    graph = nx.MultiDiGraph()
    if accounts is not None and not accounts.empty:
        ids = accounts[S.ACCOUNT_ID].astype(str).tolist()
        types = accounts[S.ACCOUNT_TYPE].astype(str).tolist() if S.ACCOUNT_TYPE in accounts else [None] * len(ids)
        graph.add_nodes_from((i, {"account_type": t}) for i, t in zip(ids, types))
    if tx.empty:
        return graph
    epoch = epoch_seconds(tx[S.TIMESTAMP]).to_numpy()
    iso = tx[S.TIMESTAMP].dt.strftime("%Y-%m-%dT%H:%M:%SZ").to_numpy()
    edges = (
        (s, d, tid, {"transaction_id": tid, "amount": a, "timestamp": t, "epoch": e, "currency": c, "status": st})
        for s, d, tid, a, t, e, c, st in zip(
            tx[S.SOURCE].to_numpy(), tx[S.DESTINATION].to_numpy(), tx[S.TRANSACTION_ID].to_numpy(),
            tx[S.AMOUNT].to_numpy(), iso, epoch, tx[S.CURRENCY].to_numpy(), tx[S.TRANSACTION_STATUS].to_numpy(),
        )
    )
    graph.add_edges_from(edges)
    return graph


def aggregate_edges(tx: pd.DataFrame) -> pd.DataFrame:
    """One row per ordered account pair: transaction count, total amount, first and last time."""
    if tx.empty:
        return pd.DataFrame(columns=["source", "target", "count", "amount", "first", "last"])
    grouped = tx.groupby([S.SOURCE, S.DESTINATION], sort=True).agg(
        count=(S.TRANSACTION_ID, "size"), amount=(S.AMOUNT, "sum"), first=(S.TIMESTAMP, "min"), last=(S.TIMESTAMP, "max")
    )
    out = grouped.reset_index().rename(columns={S.SOURCE: "source", S.DESTINATION: "target"})
    out["amount"] = out["amount"].round(2)
    return out


def build_aggregate_digraph(tx: pd.DataFrame, min_amount: float = 0.0) -> nx.DiGraph:
    """Weighted DiGraph with edge attributes `count` and `amount`. Edges below `min_amount` total are skipped."""
    graph = nx.DiGraph()
    agg = aggregate_edges(tx)
    if min_amount > 0:
        agg = agg[agg["amount"] >= min_amount]
    graph.add_edges_from(
        (s, t, {"count": int(c), "amount": float(a)})
        for s, t, c, a in zip(agg["source"], agg["target"], agg["count"], agg["amount"])
    )
    return graph
