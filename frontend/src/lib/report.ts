import type { CaseBrief, ResolvedEvidence } from "@/lib/api/schemas";
import { formatAmount, formatDateTime } from "@/lib/format";
import { CASE_STATUS_LABELS, flagLabel } from "@/lib/labels";

/** Escape text for safe use inside HTML. Notes are free text typed by analysts, so everything goes through this. */
export function escapeHtml(value: unknown): string {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const e = escapeHtml;

function evidenceHtml(ev: ResolvedEvidence): string {
  const rows = ev.transactions
    .map(
      (t) =>
        `<tr><td>${e(formatDateTime(t.timestamp))}</td><td>${e(t.source_account_id)}</td><td>${e(t.destination_account_id)}</td><td class="num">${e(formatAmount(t.amount))} ${e(t.currency)}</td><td>${e(t.transaction_id)}</td></tr>`,
    )
    .join("");
  const missing = ev.missing_transaction_ids.length
    ? `<p class="warn">Not found in the current dataset: ${e(ev.missing_transaction_ids.join(", "))}</p>`
    : "";
  return `<section class="ev"><h4>${e(ev.evidence_id)} · ${ev.kind === "path" ? "Candidate path" : "Transaction"}</h4>${
    ev.note ? `<p>${e(ev.note)}</p>` : ""
  }${missing}<table><thead><tr><th>When (UTC)</th><th>From</th><th>To</th><th>Amount</th><th>Transaction id</th></tr></thead><tbody>${rows}</tbody></table>${
    ev.kind === "path"
      ? `<p class="small">A candidate path is a time-ordered chain of real transfers. It does not show that the same funds moved along it.</p>`
      : ""
  }</section>`;
}

/** A standalone, printable HTML document for the case. No scripts, no external resources. */
export function buildReportHtml(brief: CaseBrief): string {
  const c = brief.investigation;
  const accounts = brief.accounts
    .map(({ account, report }) => {
      const findings = report.findings
        .map((f) => `<li><strong>${e(flagLabel(f.code))}</strong> (${e(f.severity)}): ${e(f.description)}</li>`)
        .join("");
      return `<section class="acct"><h3>${e(account.account_id)} · ${e(report.risk_level)} (score ${e(report.risk_score)} of 100)</h3><p>${e(report.executive_summary)}</p><ul>${findings}</ul><p class="small">Transactions: ${e(account.transaction_count)} · counterparties: ${e(account.counterparties)} · received ${e(formatAmount(account.total_inflow))} · sent ${e(formatAmount(account.total_outflow))}</p></section>`;
    })
    .join("");
  const notes = brief.notes.map((n) => `<li><span class="small">${e(formatDateTime(n.created_at))}</span><br>${e(n.body)}</li>`).join("");
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${e(c.id)} ${e(c.title)}</title><style>
body{font:15px/1.5 system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#14202b}
h1,h2,h3,h4{font-family:Georgia,serif;margin:1.4em 0 .3em}table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #c9d1d9;padding:4px 8px;text-align:left}.num{text-align:right}.small{font-size:12px;color:#4a5866}
.warn{color:#8a4b00}.box{border:1px solid #c9d1d9;background:#f6f8fa;padding:.6rem 1rem;border-radius:6px}
</style></head><body>
<h1>${e(c.title)}</h1>
<p class="small">${e(c.id)} · ${e(CASE_STATUS_LABELS[c.status])} · data source ${e(c.data_source)} · report generated ${e(formatDateTime(brief.generated_at))}</p>
${c.description ? `<p>${e(c.description)}</p>` : ""}
${brief.dataset_matches_case ? "" : `<p class="box warn">This case was opened on a different dataset (${e(c.data_source)}) than the one now active (${e(brief.current_data_source)}). Figures below come from the active dataset and may not match what the analyst saw.</p>`}
<div class="box"><strong>Human review required.</strong><ul>${brief.limitations.map((l) => `<li>${e(l)}</li>`).join("")}</ul></div>
<h2>Accounts under review</h2>${accounts || "<p>No accounts selected.</p>"}
<h2>Evidence</h2>${brief.evidence.map(evidenceHtml).join("") || "<p>No evidence collected yet.</p>"}
<h2>Analyst notes</h2>${notes ? `<ul>${notes}</ul>` : "<p>No notes.</p>"}
</body></html>`;
}

export function downloadFile(filename: string, content: string, mime: string): void {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
