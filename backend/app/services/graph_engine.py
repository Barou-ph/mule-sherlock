import pandas as pd
import networkx as nx

def account_network(account_id: str, tx: pd.DataFrame, scored: pd.DataFrame, directed: bool, max_nodes: int = 40):
    graph = nx.DiGraph() if directed else nx.Graph()
    if tx.empty:
        return graph
    selected = tx[
        (tx.source_account.astype(str) == str(account_id)) |
        (tx.target_account.astype(str) == str(account_id))
    ]
    neighbor_ids = set(selected.source_account.astype(str)) | set(selected.target_account.astype(str))
    # Keep focus account and strongest/most frequent neighbors, bounded for UI.
    degree = {}
    for row in selected.itertuples(index=False):
        degree[row.source_account] = degree.get(row.source_account, 0) + 1
        degree[row.target_account] = degree.get(row.target_account, 0) + 1
    keep = {str(account_id)} | set(sorted(
        (x for x in neighbor_ids if x != str(account_id)),
        key=lambda x: degree.get(x, 0), reverse=True
    )[:max_nodes-1])
    subset = selected[
        selected.source_account.astype(str).isin(keep) &
        selected.target_account.astype(str).isin(keep)
    ]
    for row in subset.itertuples(index=False):
        if graph.has_edge(str(row.source_account), str(row.target_account)):
            graph[str(row.source_account)][str(row.target_account)]["amount"] += float(row.amount)
            graph[str(row.source_account)][str(row.target_account)]["count"] += 1
        else:
            graph.add_edge(str(row.source_account), str(row.target_account),
                           amount=float(row.amount), count=1)
    return graph
