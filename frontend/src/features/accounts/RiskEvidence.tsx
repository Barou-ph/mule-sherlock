"use client";

import { FileText } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import { ErrorState, Notice } from "@/components/ui/States";
import { api } from "@/lib/api/endpoints";
import type { AccountRisk, ReportCreated } from "@/lib/api/schemas";
import { reportUrl } from "@/lib/config";
import { formatAmount, formatDate } from "@/lib/format";
import { flagLabel } from "@/lib/labels";

function Rule({ rule }: { rule: AccountRisk["rules"][number] }) {
  return (
    <li className="px-3 py-2.5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-medium">{flagLabel(rule.code)}</span>
        <span className="tabular rounded bg-surface-2 px-1.5 py-0.5 text-xs text-ink-2">+{rule.points} points</span>
      </div>
      <p className="mt-1 text-sm text-ink-2">{rule.description}</p>
      {rule.adjustment && <p className="mt-1 text-xs text-ink-3">{rule.adjustment}</p>}
      <p className="mt-1 text-xs text-ink-3">
        Based on {rule.transaction_count} transaction{rule.transaction_count === 1 ? "" : "s"}
        {rule.evidence_truncated ? ` (first ${rule.transaction_ids.length} cited)` : ""}.
      </p>
    </li>
  );
}

function ModelScores({ ml }: { ml: AccountRisk["ml"] }) {
  if (!ml.available) {
    return (
      <div>
        <h3 className="text-base font-semibold">Model scores</h3>
        <p className="mt-1 text-sm text-ink-2">Not available: {ml.reason}</p>
      </div>
    );
  }
  return (
    <div>
      <h3 className="text-base font-semibold">Model scores</h3>
      <p className="mt-1 text-sm text-ink-2">
        Ranked {ml.rank} of {ml.ranked_accounts} by the supervised model (score {ml.ml_score.toFixed(2)}). Unusual-behaviour percentile {Math.round(ml.anomaly_percentile)}.
        These rank accounts for review; they are not probabilities.
      </p>
      <ul className="mt-2 space-y-1 text-sm">
        {ml.top_factors.map((f) => (
          <li key={f.feature} className="flex flex-wrap gap-x-2">
            <span className="font-mono text-xs">{f.feature}</span>
            <span className="text-ink-2">{f.direction === "typical" ? "typical" : `${f.direction} than typical`} ({f.value} vs {f.typical_value})</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-ink-3">{ml.factors_note} Model {ml.model_version}; trained on synthetic data only.</p>
    </div>
  );
}

export function RiskEvidence({ risk, caseId }: { risk: AccountRisk; caseId?: string }) {
  const [report, setReport] = useState<ReportCreated | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function generate() {
    setBusy(true);
    setError(null);
    try {
      setReport(await api.createReport(risk.account_id, caseId));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Why this account was scored" description="Every point of the score comes from a rule that fired on this account's own transactions.">
      <div className="flex flex-wrap items-center gap-3">
        <span className="tabular font-serif text-5xl font-semibold leading-none">{risk.risk_score}</span>
        <div>
          <p className="text-sm text-ink-2">out of 100 · {risk.category_label}</p>
          <RiskBadge level={risk.risk_level} />
        </div>
      </div>

      <h3 className="mt-5 text-base font-semibold">Rules that fired</h3>
      {risk.rules.length === 0 ? (
        <p className="mt-2 text-sm text-ink-2">No pattern rule fired. That does not mean the account is safe.</p>
      ) : (
        <ul className="mt-2 divide-y divide-line rounded-lg border border-line">
          {risk.rules.map((r) => <Rule key={r.code} rule={r} />)}
        </ul>
      )}
      {risk.adjustments.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-2">
          {risk.adjustments.map((a) => <li key={a.code}>+{a.points}: {a.description}</li>)}
        </ul>
      )}
      {Object.keys(risk.detectors_skipped).length > 0 && (
        <Notice tone="warning" title="Some detectors could not run">{Object.keys(risk.detectors_skipped).map(flagLabel).join(", ")}: transaction direction is unknown in this dataset.</Notice>
      )}

      {risk.supporting_transactions.length > 0 && (
        <details className="mt-5">
          <summary className="cursor-pointer text-base font-semibold">
            Supporting transactions ({risk.supporting_transactions.length}{risk.supporting_transactions_total > risk.supporting_transactions.length ? ` of ${risk.supporting_transactions_total}` : ""})
          </summary>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead><tr className="text-ink-2"><th className="py-1 pr-3 font-medium">Id</th><th className="py-1 pr-3 font-medium">When</th><th className="py-1 pr-3 font-medium">From</th><th className="py-1 pr-3 font-medium">To</th><th className="py-1 text-right font-medium">Amount</th></tr></thead>
              <tbody>
                {risk.supporting_transactions.map((t) => (
                  <tr key={t.transaction_id} className="border-t border-line">
                    <td className="py-1 pr-3 font-mono text-xs">{t.transaction_id}</td>
                    <td className="py-1 pr-3">{formatDate(t.timestamp)}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{t.source_account_id}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{t.destination_account_id}</td>
                    <td className="tabular py-1 text-right">{formatAmount(t.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      <div className="mt-5"><ModelScores ml={risk.ml} /></div>

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
        <Button onClick={generate} disabled={busy}><FileText size={15} aria-hidden="true" /> {busy ? "Generating…" : "Generate report"}</Button>
        {report && (
          <span className="text-sm">
            Report {report.report_id} ready:{" "}
            <a className="text-accent hover:underline" href={reportUrl(report.report_id, "html")} target="_blank" rel="noreferrer">open as page</a>
            {" · "}
            <a className="text-accent hover:underline" href={reportUrl(report.report_id, "json")} target="_blank" rel="noreferrer">JSON</a>
            {" · "}{report.evidence.length} evidence items
          </span>
        )}
      </div>
      {error != null && <div className="mt-3"><ErrorState error={error} onRetry={generate} /></div>}
      <p className="mt-3 text-xs text-ink-3">{risk.notice}</p>
    </Card>
  );
}
