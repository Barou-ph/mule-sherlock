import networkx as nx

def account_network(account_id, tx, directed, max_nodes=40, max_hops=1):
    graph = nx.DiGraph() if directed else nx.Graph()
    if tx.empty:
        return graph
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
