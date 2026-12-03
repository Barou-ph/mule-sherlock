"use client";

import { Activity, Radio, Zap } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import { AccountLink } from "@/features/accounts/AccountLink";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { StreamScoreChange, StreamStatus, StreamTxItem } from "@/lib/api/schemas";
import { formatAmount, formatDateTime, formatInt } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import { useI18n } from "@/lib/i18n/useLang";
import { flagLabel } from "@/lib/labels";

const DEFAULT_INITIAL_RATIO = 0.9;
const LIVE_BATCH_SIZE = 40;
const INITIAL_TICK_MS = 800;
const LIVE_INTERVAL_MS = 2500;

export function StreamPanel({ onChanged }: { onChanged: () => void }) {
  const { lang, t } = useI18n();
  const stream = useApi("stream-status", (signal) => api.streamStatus({ signal }));
  const [updatedStatus, setStatus] = useState<StreamStatus | null>(null);
  const [running, setRunning] = useState(false);
  const status = updatedStatus ?? stream.data;
  const [busy, setBusy] = useState<"init" | "step" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recentTx, setRecentTx] = useState<StreamTxItem[]>([]);
  const [recentChanges, setRecentChanges] = useState<StreamScoreChange[]>([]);
  const [lastBatchMeta, setLastBatchMeta] = useState<{ ingested: number; escalations: number } | null>(null);

  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  });

  async function toggleStream() {
    if (running) {
      setRunning(false);
      return;
    }
    if (!status || busy) return;
    setError(null);
    if (status.active) {
      setRunning(true);
      return;
    }
    setBusy("init");
    try {
      const started = await api.streamStart({
        initial_ratio: DEFAULT_INITIAL_RATIO,
        batch_size: LIVE_BATCH_SIZE,
      });
      setStatus(started.status);
      setRunning(true);
      onChangedRef.current();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  const ingestNext = useCallback(async () => {
    setBusy("step");
    setError(null);
    try {
      const res = await api.streamStep({ batch_size: LIVE_BATCH_SIZE });
      setStatus(res.status);
      if (res.transactions_sample.length > 0) {
        setRecentTx((prev) => [...res.transactions_sample, ...prev].slice(0, 24));
      }
      if (res.score_changes.length > 0) {
        setRecentChanges((prev) => {
          const merged = new Map<string, StreamScoreChange>();
          for (const c of res.score_changes) merged.set(c.account_id, c);
          for (const c of prev) if (!merged.has(c.account_id)) merged.set(c.account_id, c);
          return [...merged.values()].slice(0, 16);
        });
      }
      setLastBatchMeta({ ingested: res.ingested_count, escalations: res.escalated_count });
      onChangedRef.current();
    } catch (e) {
      setError(errorMessage(e));
      setRunning(false);
    } finally {
      setBusy(null);
    }
  }, []);

  // Continuous live update loop: waits for each ingestion cycle before scheduling the next.
  useEffect(() => {
    if (!running || !status?.active || status.completed || busy !== null) return;
    const delay = lastBatchMeta === null ? INITIAL_TICK_MS : LIVE_INTERVAL_MS;
    const timer = setTimeout(() => {
      void ingestNext();
    }, delay);
    return () => clearTimeout(timer);
  }, [running, status?.active, status?.completed, busy, lastBatchMeta, ingestNext]);

  const active = Boolean(status?.active);
  const completed = Boolean(status?.completed);
  const live = running && active && !completed;

  return (
    <Card
      className={live ? "border-accent/45" : undefined}
      title={
        <span className="flex flex-wrap items-center gap-2.5">
          <Radio size={18} className={live ? "text-accent" : "text-ink-3"} aria-hidden="true" />
          <span>{t.stream.title}</span>
          {active ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-2.5 py-0.5 text-xs font-semibold text-accent">
              {live && <span className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-accent" aria-hidden="true" />}
              {completed ? t.stream.modeDone : live ? t.stream.modeLive : t.stream.modePaused}
            </span>
          ) : (
            <span className="rounded-full bg-surface-2 px-2.5 py-0.5 text-xs font-medium text-ink-2">
              {status ? t.stream.modeIdle : stream.loading ? t.common.loading : t.common.errorTitle}
            </span>
          )}
        </span>
      }
      description={t.stream.subtitle}
      action={stream.error != null ? (
        <Button size="sm" onClick={stream.reload}>{t.common.retry}</Button>
      ) : status && !completed ? (
        <Button size="sm" onClick={toggleStream} disabled={busy !== null && !running}>
          {busy === "init" ? t.stream.starting : live ? t.stream.pause : active ? t.stream.resume : t.stream.start}
        </Button>
      ) : undefined}
    >
      <div className="space-y-4">
        {error && <p role="alert" className="text-sm text-high">{error}</p>}
        {stream.error != null && <p role="alert" className="text-sm text-high">{errorMessage(stream.error)}</p>}

        {active && status && (
          <div className="space-y-4">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-2">
                <span className="tabular font-medium text-ink">
                  {t.stream.progressText(
                    formatInt(status.current_count),
                    formatInt(status.total_count),
                    status.progress_pct,
                    formatInt(status.remaining_count),
                  )}
                </span>
                <span className="flex flex-wrap items-center gap-3 tabular">
                  {status.latest_timestamp && <span>{t.stream.latestTs(formatDateTime(status.latest_timestamp))}</span>}
                  {status.last_step_ms != null && <span className="font-medium text-accent">{t.stream.latency(status.last_step_ms)}</span>}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-surface-2">
                <div
                  className="h-full rounded-full transition-all duration-500 ease-out"
                  style={{
                    width: `${Math.min(100, Math.max(0, status.progress_pct))}%`,
                    background: "linear-gradient(90deg, var(--accent) 0%, var(--series-1) 65%, var(--series-2) 100%)",
                  }}
                />
              </div>
              {lastBatchMeta && (
                <p className="text-xs font-medium text-accent">
                  {t.stream.lastBatchSummary(lastBatchMeta.ingested, lastBatchMeta.escalations)}
                </p>
              )}
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              {/* Incoming Transactions Feed */}
              <div className="rounded-xl border border-line bg-surface-2/60 p-3">
                <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold">
                  <Activity size={15} className="text-accent" aria-hidden="true" />
                  {t.stream.feedTitle}
                </h3>
                {recentTx.length === 0 ? (
                  <p className="text-xs text-ink-3">{t.stream.feedEmpty}</p>
                ) : (
                  <ul className="max-h-56 space-y-1.5 overflow-auto pr-1 text-xs">
                    {recentTx.map((tx) => (
                      <li
                        key={tx.transaction_id}
                        className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 transition-colors ${
                          tx.involves_high_risk ? "border-high/35 bg-high-soft/45" : "border-line bg-surface"
                        }`}
                      >
                        <div className="min-w-0">
                          <span className="font-mono text-[11px] text-ink-3">{tx.transaction_id}</span>
                          <div className="flex flex-wrap items-center gap-1">
                            <AccountLink id={tx.source_account_id} className="text-xs" />
                            <span aria-hidden="true">→</span>
                            <AccountLink id={tx.destination_account_id} className="text-xs" />
                            {tx.involves_high_risk && (
                              <span className="rounded-full bg-high-soft px-1.5 py-0.5 text-[10px] font-semibold text-high">
                                {t.stream.highRiskTag}
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="text-right tabular">
                          <span className="block font-semibold text-ink">
                            {formatAmount(tx.amount)} {tx.currency}
                          </span>
                          <span className="text-[11px] text-ink-3">{formatDateTime(tx.timestamp)}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Risk Score Escalations Feed */}
              <div className="rounded-xl border border-line bg-surface-2/60 p-3">
                <h3 className="mb-2 flex items-center gap-1.5 text-sm font-semibold">
                  <Zap size={15} className="text-accent" aria-hidden="true" />
                  {t.stream.reactionTitle}
                </h3>
                {recentChanges.length === 0 ? (
                  <p className="text-xs text-ink-3">{t.stream.reactionEmpty}</p>
                ) : (
                  <ul className="max-h-56 space-y-1.5 overflow-auto pr-1 text-xs">
                    {recentChanges.map((c) => (
                      <li
                        key={c.account_id}
                        className={`rounded-lg border px-2.5 py-2 ${
                          c.escalated ? "border-accent/40 bg-accent-soft/40" : "border-line bg-surface"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="flex items-center gap-2">
                            <AccountLink id={c.account_id} className="text-xs font-semibold" />
                            <RiskBadge level={c.after_level} />
                            {c.escalated && (
                              <span className="rounded-full bg-accent px-1.5 py-0.5 text-[10px] font-semibold text-accent-ink">
                                {t.stream.escalatedBadge}
                              </span>
                            )}
                          </span>
                          <span className="tabular font-semibold text-accent">
                            {t.stream.scoreUp(c.before_score, c.after_score, c.delta)}
                          </span>
                        </div>
                        {c.new_flags.length > 0 && (
                          <div className="mt-1 flex flex-wrap gap-1">
                            {c.new_flags.map((f) => (
                              <span key={f} className="rounded bg-surface-2 px-1.5 py-0.5 text-[11px] text-ink-2">
                                + {flagLabel(f, lang)}
                              </span>
                            ))}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
