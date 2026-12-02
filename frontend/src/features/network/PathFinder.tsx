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
import { useI18n } from "@/lib/i18n/useLang";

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
  const { lang, t } = useI18n();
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
      <Notice title={t.pathFinder.noticeTitle}>{t.pathFinder.noticeBody}</Notice>
      {!directed && (
        <Notice tone="warning" title={t.pathFinder.unavailableTitle}>{t.pathFinder.unavailableBody}</Notice>
      )}
      <form onSubmit={run} className="grid grid-cols-2 gap-3">
        <div className="col-span-2 sm:col-span-1"><Field label={t.pathFinder.startAccount}>{(id) => <TextInput id={id} value={source} onChange={(e) => onSource(e.target.value)} placeholder={t.pathFinder.pickOnGraph} required /> }</Field></div>
        <div className="col-span-2 sm:col-span-1"><Field label={t.pathFinder.endAccount}>{(id) => <TextInput id={id} value={target} onChange={(e) => onTarget(e.target.value)} placeholder={t.pathFinder.pickOnGraph} required /> }</Field></div>
        <Field label={t.pathFinder.timeWindow} hint={t.pathFinder.timeHint}>
          {(id) => (
            <Select id={id} value={windowHours} onChange={(e) => setWindowHours(e.target.value)}>
              {t.pathFinder.windows.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          )}
        </Field>
        <Field label={t.pathFinder.maxHops}>
          {(id) => <Select id={id} value={maxHops} onChange={(e) => setMaxHops(e.target.value)}>{[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}</Select>}
        </Field>
        <div className="col-span-2"><Field label={t.pathFinder.minHopAmount}>{(id) => <TextInput id={id} type="number" min="0" step="any" value={minAmount} onChange={(e) => setMinAmount(e.target.value)} />}</Field></div>
        <div className="col-span-2"><Button type="submit" variant="primary" disabled={!directed || state.status === "loading" || !source.trim() || !target.trim()}><Route size={15} aria-hidden="true" /> {state.status === "loading" ? t.pathFinder.searching : t.pathFinder.findPaths}</Button></div>
      </form>

      {state.status === "loading" && <LoadingBlock rows={3} label={t.pathFinder.loading} />}
      {state.status === "error" && <ErrorState error={new Error(state.error)} />}
      {result && (
        <div className="space-y-3">
          {result.truncated && <Notice tone="warning">{t.pathFinder.truncated}</Notice>}
          {result.paths.length === 0 ? (
            <EmptyState title={t.pathFinder.emptyTitle}>{t.pathFinder.emptyBody}</EmptyState>
          ) : (
            <>
              <p className="text-sm text-ink-2">{t.pathFinder.foundCount(result.path_count)}</p>
              <ol className="space-y-2">
                {result.paths.map((p, i) => {
                  const active = selectedIndex === i;
                  return (
                    <li key={i} className={cn("rounded-lg border p-3", active ? "border-accent bg-accent-soft" : "border-line")}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <label className="flex cursor-pointer items-center gap-2 font-medium">
                          <input type="radio" name="path" className="accent-[var(--accent)]" checked={active} onChange={() => onSelect(i)} />
                          {t.pathFinder.pathLabel(i, p.hop_count)}
                        </label>
                        <span className="tabular text-sm text-ink-2">{formatDuration(p.duration_seconds, lang)} · {t.pathFinder.bottleneck(formatAmount(p.bottleneck_amount))}</span>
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
                          <Popover label={t.pathFinder.addPathEvidence} align="left">
                            <CasePicker
                              actionLabel={t.pathFinder.addPath}
                              allowNew={false}
                              newCaseAccounts={[]}
                              newCaseTitle=""
                              onAdd={async (caseId) => { await api.addEvidence(caseId, { kind: "path", transaction_ids: p.hops.map((h) => h.transaction_id), note: `${p.hops[0].source_account_id} → ${p.hops[p.hops.length - 1].destination_account_id}` }); }}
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
