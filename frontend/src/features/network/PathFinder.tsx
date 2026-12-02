"use client";

import { Route } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field, Select, TextInput } from "@/components/ui/Form";
import { Popover } from "@/components/ui/Popover";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import { CasePicker } from "@/features/investigations/CasePicker";
import { AccountLink } from "@/features/accounts/AccountLink";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { CandidatePath, PathsResult } from "@/lib/api/schemas";
import { cn } from "@/components/ui/cn";
import { formatAmount, formatDateTime, formatDuration } from "@/lib/format";

export function PathFinder({
  directed,
  source,
  target,
  onSource,
  onTarget,
  selectedIndex,
  onSelect,
  onResult,
}: {
  directed: boolean;
  source: string;
  target: string;
  onSource: (v: string) => void;
  onTarget: (v: string) => void;
  selectedIndex: number | null;
  onSelect: (index: number | null) => void;
  onResult: (paths: CandidatePath[]) => void;
}) {
  const [windowHours, setWindowHours] = useState("72");
  const [maxHops, setMaxHops] = useState("4");
  const [minAmount, setMinAmount] = useState("");
  const [state, setState] = useState<{ status: "idle" | "loading" | "done" | "error"; result?: PathsResult; error?: string }>({ status: "idle" });

  async function run(event: React.FormEvent) {
    event.preventDefault();
    if (!source.trim() || !target.trim()) return;
    setState({ status: "loading" });
    onSelect(null);
    try {
      const result = await api.paths({
        source: source.trim(),
        target: target.trim(),
        window_hours: Number(windowHours),
        max_hops: Number(maxHops),
        min_amount: minAmount === "" ? undefined : Number(minAmount),
      });
      setState({ status: "done", result });
      onResult(result.paths);
      if (result.paths.length) onSelect(0);
    } catch (e) {
      setState({ status: "error", error: errorMessage(e) });
      onResult([]);
    }
  }

  const result = state.result;

  return (
    <div className="space-y-4">
      <Notice title="Candidate paths are not proof">
        A candidate path is a chain of real transfers in time order that links two accounts. It does not show that the same money moved along it.
      </Notice>
      {!directed && (
        <Notice tone="warning" title="Path search is unavailable for this dataset">
          Paths follow the direction of money, and this dataset does not record who sent and who received.
        </Notice>
      )}
      <form onSubmit={run} className="grid grid-cols-2 gap-3">
        <div className="col-span-2 sm:col-span-1"><Field label="Start account">{(id) => <TextInput id={id} value={source} onChange={(e) => onSource(e.target.value)} placeholder="Select on the graph" required /> }</Field></div>
        <div className="col-span-2 sm:col-span-1"><Field label="End account">{(id) => <TextInput id={id} value={target} onChange={(e) => onTarget(e.target.value)} placeholder="Select on the graph" required /> }</Field></div>
        <Field label="Time window" hint="All hops must fit inside it">
          {(id) => (
            <Select id={id} value={windowHours} onChange={(e) => setWindowHours(e.target.value)}>
              {[["6", "6 hours"], ["24", "24 hours"], ["72", "3 days"], ["168", "7 days"], ["720", "30 days"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          )}
        </Field>
        <Field label="Max hops">
          {(id) => <Select id={id} value={maxHops} onChange={(e) => setMaxHops(e.target.value)}>{[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}</Select>}
        </Field>
        <div className="col-span-2"><Field label="Smallest hop amount (optional)">{(id) => <TextInput id={id} type="number" min="0" step="any" value={minAmount} onChange={(e) => setMinAmount(e.target.value)} />}</Field></div>
        <div className="col-span-2"><Button type="submit" variant="primary" disabled={!directed || state.status === "loading" || !source.trim() || !target.trim()}><Route size={15} aria-hidden="true" /> {state.status === "loading" ? "Searching…" : "Find candidate paths"}</Button></div>
      </form>

      {state.status === "loading" && <LoadingBlock rows={3} label="Searching for paths" />}
      {state.status === "error" && <ErrorState error={new Error(state.error)} />}
      {result && (
        <div className="space-y-3">
          {result.truncated && <Notice tone="warning">The search hit its safety limit, so more paths may exist than are listed.</Notice>}
          {result.paths.length === 0 ? (
            <EmptyState title="No candidate path found">No chain of transfers within these limits connects the two accounts. Widen the time window or allow more hops.</EmptyState>
          ) : (
            <>
              <p className="text-sm text-ink-2">{result.path_count} candidate path{result.path_count === 1 ? "" : "s"}, shortest first.</p>
              <ol className="space-y-2">
                {result.paths.map((p, i) => {
                  const active = selectedIndex === i;
                  return (
                    <li key={i} className={cn("rounded-lg border p-3", active ? "border-accent bg-accent-soft" : "border-line")}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <label className="flex cursor-pointer items-center gap-2 font-medium">
                          <input type="radio" name="path" className="accent-[var(--accent)]" checked={active} onChange={() => onSelect(i)} />
                          Path {i + 1}: {p.hop_count} hop{p.hop_count === 1 ? "" : "s"}
                        </label>
                        <span className="tabular text-sm text-ink-2">{formatDuration(p.duration_seconds)} · bottleneck {formatAmount(p.bottleneck_amount)}</span>
                      </div>
                      {active && (
                        <div className="mt-3 space-y-3">
                          <ol className="space-y-1.5 text-sm">
                            {p.hops.map((h, k) => (
                              <li key={h.transaction_id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                                <span className="text-ink-3">{k + 1}.</span>
                                <AccountLink id={h.source_account_id} /> <span aria-hidden="true">→</span> <AccountLink id={h.destination_account_id} />
                                <span className="tabular font-medium">{formatAmount(h.amount)}</span>
                                <span className="text-ink-2">{formatDateTime(h.timestamp)}</span>
                                <span className="basis-full pl-5 font-mono text-xs text-ink-3">{h.transaction_id}</span>
                              </li>
                            ))}
                          </ol>
                          <Popover label="Add path as evidence" align="left">
                            <CasePicker
                              actionLabel="Add path"
                              allowNew={false}
                              newCaseAccounts={[]}
                              newCaseTitle=""
                              onAdd={async (caseId) => { await api.addEvidence(caseId, { kind: "path", transaction_ids: p.hops.map((h) => h.transaction_id), note: `Candidate path ${p.hops[0].source_account_id} to ${p.hops[p.hops.length - 1].destination_account_id}` }); }}
                            />
                          </Popover>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ol>
              <p className="text-xs text-ink-3">{result.notice}</p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
