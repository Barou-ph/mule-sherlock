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
import { useI18n } from "@/lib/i18n/useLang";
import { flagLabel } from "@/lib/labels";

function Rule({ rule }: { rule: AccountRisk["rules"][number] }) {
  const { lang, t } = useI18n();
  return (
    <li className="px-3 py-2.5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-medium">{flagLabel(rule.code, lang)}</span>
        <span className="tabular rounded bg-surface-2 px-1.5 py-0.5 text-xs text-ink-2">{t.riskEvidence.points(rule.points)}</span>
      </div>
      <p className="mt-1 text-sm text-ink-2">{rule.description}</p>
      {rule.adjustment && <p className="mt-1 text-xs text-ink-3">{rule.adjustment}</p>}
      <p className="mt-1 text-xs text-ink-3">
        {t.riskEvidence.basedOn(rule.transaction_count, rule.evidence_truncated, rule.transaction_ids.length)}
      </p>
    </li>
  );
}

function ModelScores({ ml }: { ml: AccountRisk["ml"] }) {
  const { t } = useI18n();
  if (!ml.available) {
    return (
      <div>
        <h3 className="text-base font-semibold">{t.riskEvidence.mlTitle}</h3>
        <p className="mt-1 text-sm text-ink-2">{t.riskEvidence.mlUnavailable(ml.reason)}</p>
      </div>
    );
  }
  return (
    <div>
      <h3 className="text-base font-semibold">{t.riskEvidence.mlTitle}</h3>
      <p className="mt-1 text-sm text-ink-2">
        {t.riskEvidence.mlSummary(ml.rank, ml.ranked_accounts, ml.ml_score.toFixed(2), Math.round(ml.anomaly_percentile))}
      </p>
      <ul className="mt-2 space-y-1 text-sm">
        {ml.top_factors.map((f) => (
          <li key={f.feature} className="flex flex-wrap gap-x-2">
            <span className="font-mono text-xs">{f.feature}</span>
            <span className="text-ink-2">
              {f.direction === "typical" ? t.riskEvidence.mlTypical : t.riskEvidence.mlDiff(f.direction, f.value, f.typical_value)}
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-ink-3">{t.riskEvidence.mlFoot(ml.factors_note, ml.model_version)}</p>
    </div>
  );
}

export function RiskEvidence({ risk, caseId }: { risk: AccountRisk; caseId?: string }) {
  const { lang, t } = useI18n();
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
    <Card title={t.riskEvidence.title} description={t.riskEvidence.desc}>
      <div className="flex flex-wrap items-center gap-3">
        <span className="tabular font-serif text-5xl font-semibold leading-none">{risk.risk_score}</span>
        <div>
          <p className="text-sm text-ink-2">{t.common.outOf100} · {risk.category_label}</p>
          <RiskBadge level={risk.risk_level} />
        </div>
      </div>

      <h3 className="mt-5 text-base font-semibold">{t.riskEvidence.rulesHeading}</h3>
      {risk.rules.length === 0 ? (
        <p className="mt-2 text-sm text-ink-2">{t.riskEvidence.noRules}</p>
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
        <Notice tone="warning" title={t.riskEvidence.skippedTitle}>{Object.keys(risk.detectors_skipped).map((c) => flagLabel(c, lang)).join(", ")}: {t.riskEvidence.skippedBody}</Notice>
      )}

      {risk.supporting_transactions.length > 0 && (
        <details className="mt-5">
          <summary className="cursor-pointer text-base font-semibold">
            {t.riskEvidence.supporting(risk.supporting_transactions.length, risk.supporting_transactions_total)}
          </summary>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead><tr className="text-ink-2"><th className="py-1 pr-3 font-medium">{t.riskEvidence.colId}</th><th className="py-1 pr-3 font-medium">{t.riskEvidence.colWhen}</th><th className="py-1 pr-3 font-medium">{t.riskEvidence.colFrom}</th><th className="py-1 pr-3 font-medium">{t.riskEvidence.colTo}</th><th className="py-1 text-right font-medium">{t.riskEvidence.colAmount}</th></tr></thead>
              <tbody>
                {risk.supporting_transactions.map((tx) => (
                  <tr key={tx.transaction_id} className="border-t border-line">
                    <td className="py-1 pr-3 font-mono text-xs">{tx.transaction_id}</td>
                    <td className="py-1 pr-3">{formatDate(tx.timestamp)}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{tx.source_account_id}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{tx.destination_account_id}</td>
                    <td className="tabular py-1 text-right">{formatAmount(tx.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      <div className="mt-5"><ModelScores ml={risk.ml} /></div>

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
        <Button onClick={generate} disabled={busy}><FileText size={15} aria-hidden="true" /> {busy ? t.riskEvidence.generating : t.riskEvidence.generateReport}</Button>
        {report && (
          <span className="text-sm">
            {t.riskEvidence.reportReady(report.report_id)}{" "}
            <a className="text-accent hover:underline" href={reportUrl(report.report_id, "html")} target="_blank" rel="noreferrer">{t.riskEvidence.openHtml}</a>
            {" · "}
            <a className="text-accent hover:underline" href={reportUrl(report.report_id, "json")} target="_blank" rel="noreferrer">JSON</a>
            {" · "}{t.riskEvidence.evidenceItems(report.evidence.length)}
          </span>
        )}
      </div>
      {error != null && <div className="mt-3"><ErrorState error={error} onRetry={generate} /></div>}
      <p className="mt-3 text-xs text-ink-3">{risk.notice}</p>
    </Card>
  );
}
