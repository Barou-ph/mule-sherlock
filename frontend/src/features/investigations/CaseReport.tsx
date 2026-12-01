"use client";

import { Download, Printer } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import { Notice } from "@/components/ui/States";
import { AccountLink } from "@/features/accounts/AccountLink";
import type { CaseBrief } from "@/lib/api/schemas";
import { formatAmount, formatDateTime, formatInt } from "@/lib/format";
import { CASE_STATUS_LABELS, flagLabel } from "@/lib/labels";
import { buildReportHtml, downloadFile } from "@/lib/report";

export function CaseReport({ brief }: { brief: CaseBrief }) {
  const c = brief.investigation;
  const base = c.id.toLowerCase();
  return (
    <Card
      title="Case report"
      description={`Generated ${formatDateTime(brief.generated_at)} from the active dataset. Everything below is data from the case or from the analysis, with nothing added.`}
      action={
        <div className="no-print flex flex-wrap gap-2">
          <Button size="sm" onClick={() => downloadFile(`${base}-report.html`, buildReportHtml(brief), "text/html")}><Download size={14} aria-hidden="true" /> HTML</Button>
          <Button size="sm" onClick={() => downloadFile(`${base}-report.json`, JSON.stringify(brief, null, 2), "application/json")}><Download size={14} aria-hidden="true" /> JSON</Button>
          <Button size="sm" onClick={() => window.print()}><Printer size={14} aria-hidden="true" /> Print or save as PDF</Button>
        </div>
      }
    >
      <div className="space-y-5">
        {!brief.dataset_matches_case && (
          <Notice tone="warning" title="Different dataset than when the case was opened">
            The case was opened on {c.data_source}; the active dataset is {brief.current_data_source}. Figures here come from the active dataset and evidence that no longer exists in it is marked missing.
          </Notice>
        )}
        <Notice title="Human review required">
          <ul className="list-disc pl-5">{brief.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </Notice>
        <div>
          <h3 className="text-xl font-semibold">{c.title}</h3>
          <p className="text-sm text-ink-2">{c.id} · {CASE_STATUS_LABELS[c.status]} · opened {formatDateTime(c.created_at)}</p>
          {c.description && <p className="mt-2">{c.description}</p>}
        </div>

        <section>
          <h3 className="text-lg font-semibold">Accounts under review</h3>
          {brief.accounts.length === 0 ? <p className="text-ink-2">No accounts selected.</p> : (
            <ul className="mt-2 space-y-3">
              {brief.accounts.map(({ account, report }) => (
                <li key={account.account_id} className="rounded-lg border border-line p-3">
                  <p className="flex flex-wrap items-center gap-2"><AccountLink id={account.account_id} /> <RiskBadge level={report.risk_level} /> <span className="tabular text-sm text-ink-2">score {report.risk_score} of 100</span></p>
                  <p className="mt-1 text-sm text-ink-2">{report.executive_summary}</p>
                  <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">
                    {report.findings.map((f) => <li key={f.code}><strong>{flagLabel(f.code)}</strong> ({f.severity}): {f.description}</li>)}
                  </ul>
                  <p className="tabular mt-2 text-xs text-ink-3">{formatInt(account.transaction_count)} transactions · {formatInt(account.counterparties)} counterparties · received {formatAmount(account.total_inflow)} · sent {formatAmount(account.total_outflow)}</p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className="text-lg font-semibold">Evidence</h3>
          {brief.evidence.length === 0 ? <p className="text-ink-2">No evidence collected yet.</p> : (
            <ul className="mt-2 space-y-3">
              {brief.evidence.map((ev) => (
                <li key={ev.evidence_id} className="rounded-lg border border-line p-3">
                  <p className="font-medium">{ev.evidence_id} · {ev.kind === "path" ? "Candidate path" : "Transaction"}</p>
                  {ev.note && <p className="text-sm text-ink-2">{ev.note}</p>}
                  {ev.missing_transaction_ids.length > 0 && <p className="text-sm text-medium">Not found in the current dataset: {ev.missing_transaction_ids.join(", ")}</p>}
                  <ul className="mt-2 space-y-0.5 text-sm">
                    {ev.transactions.map((t) => (
                      <li key={t.transaction_id} className="tabular">{formatDateTime(t.timestamp)} · {t.source_account_id} → {t.destination_account_id} · {formatAmount(t.amount)} {t.currency} · <span className="font-mono text-xs text-ink-3">{t.transaction_id}</span></li>
                    ))}
                  </ul>
                  {ev.kind === "path" && <p className="mt-2 text-xs text-ink-3">A candidate path does not show that the same funds moved along it.</p>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className="text-lg font-semibold">Analyst notes</h3>
          {brief.notes.length === 0 ? <p className="text-ink-2">No notes.</p> : (
            <ul className="mt-2 space-y-2">{brief.notes.map((n) => <li key={n.id} className="text-sm"><span className="text-xs text-ink-3">{formatDateTime(n.created_at)}</span><br /><span className="whitespace-pre-wrap">{n.body}</span></li>)}</ul>
          )}
        </section>
      </div>
    </Card>
  );
}
