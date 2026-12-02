"""Candidate transaction paths between two accounts.

A *candidate path* is a chain of transactions A->B, B->C, ... such that each hop
starts at the account the previous hop ended at, hops are not earlier than the
hop before them, the whole chain fits in a time window, and no account repeats
(so cycles cannot cause endless exploration).

IMPORTANT: such a chain shows that the accounts are connected in time order. It
does NOT show that the same funds moved along it. Results must be presented as
candidates for human review.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right

import pandas as pd

from app.data import schemas as S
from app.services.serializers import iso

NOTICE = (
    "Candidate transaction paths only: time-ordered chains of transfers that connect the two accounts. "
    "They do not show that the same funds moved along the path."
)
_EPOCH = pd.Timestamp("1970-01-01", tz="UTC")
HARD_CAP_FOUND = 2000


def find_candidate_paths(
    tx: pd.DataFrame,
    source: str,
    target: str,
    *,
    window_hours: float = 72.0,
    max_hops: int = 4,
    min_amount: float | None = None,
    max_paths: int = 20,
    max_expansions: int = 200_000,
) -> dict:
    if source == target:
        raise ValueError("source and target must be different accounts.")
    if max_hops < 1 or window_hours <= 0 or max_paths < 1:
        raise ValueError("max_hops, window_hours and max_paths must be positive.")

    df = tx if min_amount is None else tx[tx[S.AMOUNT] >= min_amount]
    seconds = (df[S.TIMESTAMP] - _EPOCH).dt.total_seconds().to_numpy()
    order = seconds.argsort(kind="stable")
    adjacency: dict[str, tuple[list[float], list[tuple]]] = {}
    ids = df[S.TRANSACTION_ID].to_numpy()
    srcs, dsts = df[S.SOURCE].astype(str).to_numpy(), df[S.DESTINATION].astype(str).to_numpy()
    amounts, stamps = df[S.AMOUNT].to_numpy(), df[S.TIMESTAMP].to_numpy()
    for i in order:
        times, edges = adjacency.setdefault(srcs[i], ([], []))
        times.append(float(seconds[i]))
        edges.append((str(ids[i]), dsts[i], float(amounts[i]), stamps[i]))

    window = window_hours * 3600.0
    found: list[list[dict]] = []
    state = {"expansions": 0, "truncated": False}

    def dfs(node: str, last_t: float, start_t: float | None, visited: frozenset[str], hops: list[dict]) -> None:
        times, edges = adjacency.get(node, ([], []))
        lo = bisect_left(times, last_t)
        hi = len(times) if start_t is None else bisect_right(times, start_t + window)
        for i in range(lo, hi):
            if state["expansions"] >= max_expansions or len(found) >= HARD_CAP_FOUND:
                state["truncated"] = True
                return
            state["expansions"] += 1
            tid, nxt, amount, stamp = edges[i]
            if nxt in visited:
                continue
            hop = {"transaction_id": tid, "source_account_id": node, "destination_account_id": nxt,
                   "amount": round(amount, 2), "timestamp": iso(stamp), "_t": times[i]}
            if nxt == target:
                found.append(hops + [hop])
            elif len(hops) + 1 < max_hops:
                dfs(nxt, times[i], times[i] if start_t is None else start_t, visited | {nxt}, hops + [hop])

    dfs(source, float("-inf"), None, frozenset({source}), [])

    paths = []
    for hops in found:
        duration = hops[-1]["_t"] - hops[0]["_t"]
        clean = [{k: v for k, v in h.items() if k != "_t"} for h in hops]
        paths.append(
            {
                "hops": clean,
                "hop_count": len(clean),
                "start": clean[0]["timestamp"],
                "end": clean[-1]["timestamp"],
                "duration_seconds": round(duration, 1),
                "first_amount": clean[0]["amount"],
                "last_amount": clean[-1]["amount"],
                "bottleneck_amount": min(h["amount"] for h in clean),
            }
        )
    paths.sort(key=lambda p: (p["hop_count"], p["duration_seconds"], -p["bottleneck_amount"],
                              p["hops"][0]["transaction_id"]))
    return {
        "source_account_id": source,
        "target_account_id": target,
        "parameters": {"window_hours": window_hours, "max_hops": max_hops, "min_amount": min_amount,
                       "max_paths": max_paths},
        "path_count": len(paths),
        "paths": paths[:max_paths],
        "truncated": bool(state["truncated"]),
        "expansions": state["expansions"],
        "notice": NOTICE,
    }
