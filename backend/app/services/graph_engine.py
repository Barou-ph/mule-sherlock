"""Graph construction and transaction filtering for API views."""
from __future__ import annotations
import pandas as pd
import networkx as nx
from app.data import schemas as S
from app.services.serializers import iso


def filter_transactions(tx: pd.DataFrame, start=None, end=None, min_amount=None, max_amount=None, transaction_type=None):
    view = tx
    if start is not None:
        view = view[view[S.TIMESTAMP] >= start]
    if end is not None:
        view = view[view[S.TIMESTAMP] <= end]
    if min_amount is not None:
        view = view[view[S.AMOUNT] >= float(min_amount)]
    if max_amount is not None:
        view = view[view[S.AMOUNT] <= float(max_amount)]
    if transaction_type:
        view = view[view[S.TRANSACTION_TYPE].astype(str).str.upper() == str(transaction_type).upper()]
    return view


def build_network(tx: pd.DataFrame, scored: pd.DataFrame, directed: bool, focus: str | None = None,
                  max_nodes: int = 60, seed_count: int = 12):
    if tx.empty:
        return {"nodes": [], "edges": [], "truncated": False, "total_candidates": 0}
    if focus is not None:
        focus = str(focus)
        selected = tx[(tx[S.SOURCE].astype(str) == focus) | (tx[S.DESTINATION].astype(str) == focus)]
        candidate_ids = set(selected[S.SOURCE].astype(str)) | set(selected[S.DESTINATION].astype(str))
        candidate_ids.discard(focus)
        degree = selected.groupby(S.SOURCE).size().add(selected.groupby(S.DESTINATION).size(), fill_value=0)
        ordered = sorted(candidate_ids, key=lambda x: (-float(degree.get(x, 0)), x))
        total_candidates = len(ordered)
        keep = {focus, *ordered[:max(0, max_nodes - 1)]}
        is_seed = set()
    else:
        if tx.empty:
            return {"nodes": [], "edges": [], "truncated": False, "total_candidates": 0}
        totals = scored.assign(_id=scored.account_id.astype(str)).sort_values(["risk_score", "transaction_count", "_id"], ascending=[False, False, True])
        seeds = [str(x) for x in totals.account_id.head(seed_count)]
        seed_set = set(seeds)
        related = tx[tx[S.SOURCE].astype(str).isin(seed_set) | tx[S.DESTINATION].astype(str).isin(seed_set)]
        candidates = set(related[S.SOURCE].astype(str)) | set(related[S.DESTINATION].astype(str))
        ordered = seeds + sorted(candidates - seed_set)
        total_candidates = len(candidates)
        keep = set(ordered[:max_nodes])
        is_seed = seed_set
        selected = related
    selected = selected[selected[S.SOURCE].astype(str).isin(keep) & selected[S.DESTINATION].astype(str).isin(keep)]
    groups = {}
    for r in selected.itertuples(index=False):
        src, dst = str(getattr(r, S.SOURCE)), str(getattr(r, S.DESTINATION))
        if not directed and dst < src:
            src, dst = dst, src
        edge_id = f"{src}>{dst}" if directed else f"{src}~{dst}"
        entry = groups.setdefault(edge_id, {"id": edge_id, "source": src, "target": dst, "amount": 0.0,
            "transaction_count": 0, "first_timestamp": None, "last_timestamp": None})
        entry["amount"] += float(getattr(r, S.AMOUNT)); entry["transaction_count"] += 1
        stamp = getattr(r, S.TIMESTAMP)
        if entry["first_timestamp"] is None or stamp < entry["first_timestamp"]: entry["first_timestamp"] = stamp
        if entry["last_timestamp"] is None or stamp > entry["last_timestamp"]: entry["last_timestamp"] = stamp
    edges = []
    for e in groups.values():
        e["amount"] = round(e["amount"], 2)
        e["first_timestamp"], e["last_timestamp"] = iso(e["first_timestamp"]), iso(e["last_timestamp"])
        edges.append(e)
    edges.sort(key=lambda e: (-e["amount"], e["id"]))
    account_ids = scored.account_id.astype(str)
    visible = account_ids.isin(keep)
    risk = scored.loc[visible].set_index(account_ids[visible]).to_dict("index")
    nodes = []
    for nid in keep:
        r = risk.get(nid, {})
        nodes.append({"id": nid, "label": nid, "risk_score": int(r.get("risk_score", 0)),
            "risk_level": r.get("risk_level", "LOW"), "account_type": str(r.get("account_type") or "UNKNOWN"),
            "account_status": str(r.get("account_status") or "UNKNOWN"),
            "transaction_count": int(r.get("transaction_count", 0)), "flags": list(r.get("flags") or []),
            "is_focus": focus is not None and nid == focus, "is_seed": nid in is_seed})
    nodes.sort(key=lambda n: (not n["is_focus"], not n["is_seed"], -n["risk_score"], n["id"]))
    return {"nodes": nodes, "edges": edges, "truncated": total_candidates + (1 if focus else 0) > len(keep),
            "total_candidates": total_candidates}


def account_network(account_id, tx, directed, max_nodes=40, max_hops=1):
    # Legacy graph interface retained for the original account investigation routes.
    graph = nx.DiGraph() if directed else nx.Graph()
    if tx.empty: return graph
    focus = str(account_id)
    selected = tx[(tx.source_account.astype(str) == focus) | (tx.target_account.astype(str) == focus)]
    neighbors = set(selected.source_account.astype(str)) | set(selected.target_account.astype(str))
    degree = {}
    for r in selected.itertuples(index=False):
        degree[r.source_account] = degree.get(r.source_account, 0) + 1
        degree[r.target_account] = degree.get(r.target_account, 0) + 1
    keep = {focus} | set(sorted((n for n in neighbors if n != focus), key=lambda n: degree.get(n,0), reverse=True)[:max_nodes-1])
    selected = selected[selected.source_account.astype(str).isin(keep) & selected.target_account.astype(str).isin(keep)]
    for r in selected.itertuples(index=False):
        s,t = str(r.source_account),str(r.target_account)
        if graph.has_edge(s,t):
            graph[s][t]["amount"] += float(r.amount); graph[s][t]["count"] += 1
            graph[s][t]["transaction_ids"].append(str(r.transaction_id))
        else:
            graph.add_edge(s,t,amount=float(r.amount),count=1,transaction_ids=[str(r.transaction_id)])
    return graph
