"""Network views over the transaction table.

Nodes are accounts; an edge aggregates every transaction between an ordered
pair of accounts (or an unordered pair when the dataset has no direction).
The aggregated edge carries counts and time bounds only; the transactions
behind it are fetched from the transactions endpoint, so nothing is hidden.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.data import schemas as S
from app.services.serializers import iso


def filter_transactions(
    tx: pd.DataFrame,
    start: pd.Timestamp | None = None,
    end: pd.Timestamp | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
    transaction_type: str | None = None,
) -> pd.DataFrame:
    mask = pd.Series(True, index=tx.index)
    if start is not None:
        mask &= tx[S.TIMESTAMP] >= start
    if end is not None:
        mask &= tx[S.TIMESTAMP] <= end
    if min_amount is not None:
        mask &= tx[S.AMOUNT] >= min_amount
    if max_amount is not None:
        mask &= tx[S.AMOUNT] <= max_amount
    if transaction_type:
        mask &= tx[S.TRANSACTION_TYPE] == transaction_type.upper()
    return tx[mask]


def build_network(
    tx: pd.DataFrame,
    scored: pd.DataFrame,
    directed: bool,
    focus: str | None = None,
    max_nodes: int = 60,
    seed_count: int = 12,
) -> dict:
    """Return {nodes, edges, truncated, total_candidates}.

    With `focus`, the view is that account plus its most active counterparties.
    Without it, the view is the highest-scored accounts that transact in `tx`
    plus their most active counterparties. Edges between any two kept accounts
    are included, so structure among neighbours (rings, chains) stays visible.
    """
    empty = {"nodes": [], "edges": [], "truncated": False, "total_candidates": 0}
    if tx.empty:
        return empty
    src, dst = tx[S.SOURCE].astype(str), tx[S.DESTINATION].astype(str)

    if focus is not None:
        seeds = {focus}
    else:
        active = set(src) | set(dst)
        ranked = scored[scored.account_id.isin(active)].sort_values(
            ["risk_score", "transaction_count", "account_id"], ascending=[False, False, True]
        )
        seeds = set(ranked.head(seed_count).account_id)
    if not seeds:
        return empty

    touching = tx[src.isin(seeds) | dst.isin(seeds)]
    counts = pd.concat([touching[S.SOURCE], touching[S.DESTINATION]]).astype(str).value_counts()
    counts = counts[~counts.index.isin(seeds)]
    budget = max(max_nodes - len(seeds), 0)
    keep = seeds | set(counts.head(budget).index)
    truncated = len(counts) > budget

    sub = tx[src.isin(keep) & dst.isin(keep)]
    a, b = sub[S.SOURCE].astype(str).to_numpy(), sub[S.DESTINATION].astype(str).to_numpy()
    if not directed:
        a, b = np.where(a <= b, a, b), np.where(a <= b, b, a)
    grouped = (
        pd.DataFrame({"s": a, "t": b, "amount": sub[S.AMOUNT].to_numpy(), "ts": sub[S.TIMESTAMP].to_numpy()})
        .groupby(["s", "t"], sort=True)
        .agg(amount=("amount", "sum"), count=("amount", "size"), first=("ts", "min"), last=("ts", "max"))
        .reset_index()
    )
    sep = ">" if directed else "~"
    edges = [
        {
            "id": f"{r.s}{sep}{r.t}",
            "source": r.s,
            "target": r.t,
            "amount": round(float(r.amount), 2),
            "transaction_count": int(r.count),
            "first_timestamp": iso(r.first),
            "last_timestamp": iso(r.last),
        }
        for r in grouped.itertuples()
    ]

    info = scored.set_index("account_id")
    nodes = []
    for node in sorted(keep):
        if node not in info.index:
            continue
        row = info.loc[node]
        nodes.append(
            {
                "id": node,
                "label": node,
                "risk_score": int(row["risk_score"]),
                "risk_level": row["risk_level"],
                "account_type": None if pd.isna(row.get("account_type")) else str(row["account_type"]),
                "account_status": None if pd.isna(row.get("account_status")) else str(row["account_status"]),
                "transaction_count": int(row.get("transaction_count", 0)),
                "flags": list(row.get("flags") or []),
                "is_focus": node == focus,
                "is_seed": node in seeds,
            }
        )
    return {"nodes": nodes, "edges": edges, "truncated": truncated, "total_candidates": int(len(counts))}
