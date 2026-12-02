"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Field, Segmented, Select, TextInput } from "@/components/ui/Form";
import { RiskBadge } from "@/components/ui/Risk";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import { DataTable, type Column } from "@/components/ui/Table";
import { NetworkCanvas, NetworkLegend, type PathHighlight } from "@/components/network/NetworkCanvas";
import { AccountLink } from "@/features/accounts/AccountLink";
import { EdgeInspector } from "@/features/network/EdgeInspector";
import { NodeInspector } from "@/features/network/NodeInspector";
import { PathFinder } from "@/features/network/PathFinder";
import { missingPathNodes, withPathOverlay } from "@/features/network/pathOverlay";
import { api } from "@/lib/api/endpoints";
import type { CandidatePath, NetworkNode, RiskLevel } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { useUrlState } from "@/lib/hooks/useUrlState";
import { formatInt, toUtcIso } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { RISK_LEVELS, riskLabel } from "@/lib/risk";

type Tab = "selection" | "paths" | "accounts";

export function NetworkView() {
  const { lang, t } = useI18n();
  const url = useUrlState();
  const focus = url.get("focus");
  const start = url.get("start");
  const end = url.get("end");
  const minAmount = url.get("min_amount");
  const maxAmount = url.get("max_amount");
  const maxNodes = Number(url.get("max_nodes", "60")) || 60;

  const [levels, setLevels] = useState<Set<RiskLevel>>(new Set(RISK_LEVELS));
  const [accountType, setAccountType] = useState("");
  const [search, setSearch] = useState("");
  const [tab, setTab] = useState<Tab>("selection");
  const [selNode, setSelNode] = useState<string | null>(null);
  const [selEdge, setSelEdge] = useState<string | null>(null);
  const [pathSource, setPathSource] = useState("");
  const [pathTarget, setPathTarget] = useState("");
  const [paths, setPaths] = useState<CandidatePath[]>([]);
  const [pathIndex, setPathIndex] = useState<number | null>(null);

  const query = { max_nodes: maxNodes, start: toUtcIso(start), end: toUtcIso(end, true), min_amount: minAmount, max_amount: maxAmount };
  const net = useApi(`network:${focus}:${JSON.stringify(query)}`, (signal) =>
    focus ? api.accountNetwork(focus, query, { signal }) : api.networkOverview({ ...query, seed_count: 12 }, { signal }),
  );

  const data = net.data;
  const directed = data?.directed ?? true;
  const selectedPath = pathIndex !== null ? (paths[pathIndex] ?? null) : null;

  // Accounts on the chosen path that the graph view does not contain are looked up, so the path is drawn in full.
  const missing = useMemo(() => (data && selectedPath ? missingPathNodes(selectedPath, data.nodes) : []), [data, selectedPath]);
  const extra = useApi(missing.length ? `path-nodes:${missing.join(",")}` : null, async (signal) => {
    const accounts = await Promise.all(missing.map((id) => api.account(id, { signal })));
    return accounts.map<NetworkNode>((a) => ({
      id: a.account_id,
      label: a.account_id,
      risk_score: a.risk_score,
      risk_level: a.risk_level,
      account_type: a.account_type,
      account_status: a.account_status,
      transaction_count: a.transaction_count,
      flags: a.flags,
      is_focus: false,
      is_seed: false,
    }));
  });
  const pathReady = missing.length === 0 || extra.data !== null;

  const merged = useMemo(
    () => withPathOverlay(data?.nodes ?? [], data?.edges ?? [], pathReady ? selectedPath : null, extra.data ?? [], directed),
    [data, selectedPath, extra.data, directed, pathReady],
  );

  // Property filters (risk level, account type) are applied in the browser on top of the server-side time and amount filters.
  const view = useMemo(() => {
    const onPath = new Set(pathReady && selectedPath ? [selectedPath.hops[0].source_account_id, ...selectedPath.hops.map((h) => h.destination_account_id)] : []);
    const nodes = merged.nodes.filter(
      (n) => n.is_focus || onPath.has(n.id) || (levels.has(n.risk_level) && (accountType === "" || n.account_type === accountType)),
    );
    const ids = new Set(nodes.map((n) => n.id));
    return { nodes, edges: merged.edges.filter((e) => ids.has(e.source) && ids.has(e.target)) };
  }, [merged, levels, accountType, selectedPath, pathReady]);

  const highlight: PathHighlight | null = useMemo(
    () =>
      pathReady && selectedPath
        ? {
            nodeIds: [selectedPath.hops[0].source_account_id, ...selectedPath.hops.map((h) => h.destination_account_id)],
            hops: selectedPath.hops.map((h) => [h.source_account_id, h.destination_account_id] as [string, string]),
          }
        : null,
    [selectedPath, pathReady],
  );

  const needle = search.trim().toLowerCase();
  const matchIds = useMemo(() => (needle.length >= 2 ? view.nodes.filter((n) => n.id.toLowerCase().includes(needle)).map((n) => n.id) : []), [view.nodes, needle]);

  const selectedNode = selNode ? view.nodes.find((n) => n.id === selNode) ?? null : null;
  const selectedEdge = selEdge ? view.edges.find((e) => e.id === selEdge) ?? null : null;
  const accountTypes = [...new Set((data?.nodes ?? []).map((n) => n.account_type))].sort();

  function pickNode(id: string | null) {
    setSelNode(id);
    setSelEdge(null);
    if (id) setTab("selection");
  }
  function pickEdge(id: string | null) {
    setSelEdge(id);
    setSelNode(null);
    if (id) setTab("selection");
  }
  function resetView() {
    setSelNode(null);
    setSelEdge(null);
    setPaths([]);
    setPathIndex(null);
  }
  function explore(id: string) {
    resetView();
    url.set({ focus: id });
  }
  function toggleLevel(level: RiskLevel) {
    setLevels((prev) => {
      const next = new Set(prev);
      if (next.has(level)) next.delete(level);
      else next.add(level);
      return next;
    });
  }

  const listColumns: Column<NetworkNode>[] = [
    { key: "id", header: t.networkPage.colAccount, cell: (n) => <AccountLink id={n.id} /> },
    { key: "risk", header: t.networkPage.colRisk, cell: (n) => <RiskBadge level={n.risk_level} /> },
    { key: "score", header: t.networkPage.colScore, align: "right", cell: (n) => n.risk_score },
    { key: "tx", header: t.networkPage.colTx, align: "right", cell: (n) => formatInt(n.transaction_count) },
  ];

  const filtersActive = Boolean(start || end || minAmount || maxAmount) || levels.size < 3 || accountType !== "";

  return (
    <>
      <PageHeader
        title={t.networkPage.title}
        subtitle={focus ? <>{t.networkPage.showing} <span className="font-mono">{focus}</span> {t.networkPage.subtitleFocus}</> : t.networkPage.subtitleOverview}
        actions={focus ? <Button onClick={() => { resetView(); url.set({ focus: null }); }}>{t.networkPage.backOverview}</Button> : undefined}
      />

      <div className="space-y-4">
        <Card>
          <form role="search" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => {
            e.preventDefault();
            if (matchIds.length === 1) pickNode(matchIds[0]);
          }}>
            <div className="sm:col-span-2">
              <Field label={t.networkPage.findLabel} hint={t.networkPage.findHint}>
                {(id) => (
                  <div className="flex gap-2">
                    <TextInput id={id} type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t.networkPage.findPlaceholder} />
                    <Button type="button" onClick={() => search.trim() && explore(search.trim())} disabled={!search.trim()}><Search size={15} aria-hidden="true" /> {t.networkPage.explore}</Button>
                  </div>
                )}
              </Field>
              {needle.length >= 2 && <p className="mt-1 text-xs text-ink-2" role="status">{t.networkPage.matchesInView(matchIds.length)}{matchIds.length > 0 ? `: ${matchIds.slice(0, 4).join(", ")}${matchIds.length > 4 ? "…" : ""}` : ""}</p>}
            </div>
            <Field label={t.networkPage.fromDate}>{(id) => <TextInput id={id} type="date" value={start} onChange={(e) => url.set({ start: e.target.value })} />}</Field>
            <Field label={t.networkPage.toDate}>{(id) => <TextInput id={id} type="date" value={end} onChange={(e) => url.set({ end: e.target.value })} />}</Field>
            <Field label={t.networkPage.minAmount}>{(id) => <TextInput id={id} type="number" min="0" step="any" value={minAmount} onChange={(e) => url.set({ min_amount: e.target.value })} placeholder={t.networkPage.noMin} />}</Field>
            <Field label={t.networkPage.maxAmount}>{(id) => <TextInput id={id} type="number" min="0" step="any" value={maxAmount} onChange={(e) => url.set({ max_amount: e.target.value })} placeholder={t.networkPage.noMax} />}</Field>
            <Field label={t.networkPage.accountType}>
              {(id) => (
                <Select id={id} value={accountType} onChange={(e) => setAccountType(e.target.value)}>
                  <option value="">{t.networkPage.allTypes}</option>
                  {accountTypes.map((tp) => <option key={tp} value={tp}>{tp.charAt(0) + tp.slice(1).toLowerCase()}</option>)}
                </Select>
              )}
            </Field>
            <Field label={t.networkPage.maxAccounts}>
              {(id) => (
                <Select id={id} value={String(maxNodes)} onChange={(e) => url.set({ max_nodes: e.target.value })}>
                  {[30, 60, 100, 150].map((n) => <option key={n} value={n}>{n}</option>)}
                </Select>
              )}
            </Field>
            <fieldset className="sm:col-span-2">
              <legend className="mb-1 text-sm font-medium">{t.networkPage.riskLevelsShown}</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-1">
                {RISK_LEVELS.map((l) => (
                  <label key={l} className="inline-flex items-center gap-1.5 text-sm">
                    <input type="checkbox" className="h-4 w-4 accent-[var(--accent)]" checked={levels.has(l)} onChange={() => toggleLevel(l)} />
                    {riskLabel(l, lang)}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="flex items-end sm:col-span-2 lg:col-span-4">
              <Button type="button" disabled={!filtersActive} onClick={() => { setLevels(new Set(RISK_LEVELS)); setAccountType(""); url.set({ start: null, end: null, min_amount: null, max_amount: null }); }}>{t.common.resetFilters}</Button>
            </div>
          </form>
        </Card>

        {net.error != null ? (
          <ErrorState error={net.error} onRetry={net.reload} />
        ) : !data ? (
          <LoadingBlock rows={8} label={t.networkPage.loading} />
        ) : (
          <>
            {!data.directed && <Notice tone="warning" title={t.networkPage.unknownDirTitle}>{t.networkPage.unknownDirBody}</Notice>}
            {data.note && <Notice>{data.note}</Notice>}
            <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_26rem]">
              <div className="min-w-0 space-y-3">
                <div className={net.loading ? "opacity-60 transition-opacity" : undefined}>
                  <NetworkCanvas
                    nodes={view.nodes}
                    edges={view.edges}
                    directed={data.directed}
                    selectedNodeId={selNode}
                    selectedEdgeId={selEdge}
                    matchIds={matchIds}
                    highlightedPath={highlight}
                    onSelectNode={pickNode}
                    onSelectEdge={pickEdge}
                    height={600}
                  />
                </div>
                <NetworkLegend directed={data.directed} />
                <p className="text-sm text-ink-2 tabular" role="status">
                  {t.networkPage.drawnSummary(formatInt(view.nodes.length), formatInt(view.edges.length))}
                  {data.filtered_transaction_count !== undefined && <> {t.networkPage.fromTx(formatInt(data.filtered_transaction_count))}</>}.
                  {data.truncated && <> {t.networkPage.truncatedNote(formatInt(data.total_candidates))}</>}
                </p>
              </div>

              <aside className="min-w-0 space-y-3" aria-label={t.networkPage.tabSelection}>
                <Segmented
                  label={t.networkPage.tabSelection}
                  value={tab}
                  onChange={setTab}
                  options={[{ value: "selection", label: t.networkPage.tabSelection }, { value: "paths", label: t.networkPage.tabPaths }, { value: "accounts", label: t.networkPage.tabAccounts }]}
                />
                <Card bodyClassName="p-4">
                  {tab === "selection" && (
                    selectedNode ? (
                      <NodeInspector node={selectedNode} onFocus={explore} onPathStart={(id) => { setPathSource(id); setTab("paths"); }} onPathEnd={(id) => { setPathTarget(id); setTab("paths"); }} />
                    ) : selectedEdge ? (
                      <EdgeInspector key={selectedEdge.id} edge={selectedEdge} directed={data.directed} />
                    ) : (
                      <EmptyState title={t.networkPage.nothingTitle}>{t.networkPage.nothingBody}</EmptyState>
                    )
                  )}
                  {tab === "paths" && (
                    <PathFinder
                      directed={data.directed}
                      source={pathSource}
                      target={pathTarget}
                      onSource={setPathSource}
                      onTarget={setPathTarget}
                      selectedIndex={pathIndex}
                      onSelect={setPathIndex}
                      onResult={(p) => setPaths(p)}
                    />
                  )}
                  {tab === "accounts" && (
                    view.nodes.length === 0 ? (
                      <EmptyState title={t.networkPage.noAccountsInView} />
                    ) : (
                      <div className="max-h-[34rem] overflow-auto">
                        <DataTable
                          caption={t.networkPage.tabAccounts}
                          columns={listColumns}
                          rows={[...view.nodes].sort((a, b) => b.risk_score - a.risk_score || a.id.localeCompare(b.id))}
                          rowKey={(n) => n.id}
                          selectedKey={selNode}
                          onRowClick={(n) => pickNode(n.id)}
                        />
                      </div>
                    )
                  )}
                </Card>
                {extra.error != null && <ErrorState error={extra.error} onRetry={extra.reload} />}
              </aside>
            </div>
          </>
        )}
      </div>
    </>
  );
}
