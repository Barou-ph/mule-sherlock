import type { CaseBrief, ResolvedEvidence } from "@/lib/api/schemas";
import { formatAmount, formatDateTime } from "@/lib/format";
import type { Lang } from "@/lib/i18n/translations";
import { caseStatusLabel, flagLabel } from "@/lib/labels";
import { riskLabel } from "@/lib/risk";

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

function evidenceHtml(ev: ResolvedEvidence, lang: Lang): string {
  const vi = lang === "vi";
  const rows = ev.transactions
    .map(
      (t) =>
        `<tr><td>${e(formatDateTime(t.timestamp))}</td><td>${e(t.source_account_id)}</td><td>${e(t.destination_account_id)}</td><td class="num">${e(formatAmount(t.amount))} ${e(t.currency)}</td><td>${e(t.transaction_id)}</td></tr>`,
    )
    .join("");
  const missing = ev.missing_transaction_ids.length
    ? `<p class="warn">${vi ? "Không tìm thấy trong bộ dữ liệu đang dùng" : "Not found in the current dataset"}: ${e(ev.missing_transaction_ids.join(", "))}</p>`
    : "";
  const kindLabel = ev.kind === "path" ? (vi ? "Đường đi gợi ý" : "Candidate path") : (vi ? "Giao dịch" : "Transaction");
  return `<section class="ev"><h4>${e(ev.evidence_id)} · ${kindLabel}</h4>${
    ev.note ? `<p>${e(ev.note)}</p>` : ""
  }${missing}<table><thead><tr><th>${vi ? "Thời gian (UTC)" : "When (UTC)"}</th><th>${vi ? "Từ" : "From"}</th><th>${vi ? "Đến" : "To"}</th><th>${vi ? "Số tiền" : "Amount"}</th><th>${vi ? "Mã giao dịch" : "Transaction id"}</th></tr></thead><tbody>${rows}</tbody></table>${
    ev.kind === "path"
      ? `<p class="small">${vi ? "Đường đi gợi ý là chuỗi chuyển tiền thực tế theo thời gian. Nó không chứng minh cùng một khoản tiền đã chạy qua." : "A candidate path is a time-ordered chain of real transfers. It does not show that the same funds moved along it."}</p>`
      : ""
  }</section>`;
}

/** A standalone, printable HTML document for the case. No scripts, no external resources. */
export function buildReportHtml(brief: CaseBrief, lang: Lang = "en"): string {
  const vi = lang === "vi";
  const c = brief.investigation;
  const accounts = brief.accounts
    .map(({ account, report }) => {
      const findings = report.findings
        .map((f) => `<li><strong>${e(flagLabel(f.code, lang))}</strong> (${e(f.severity)}): ${e(f.description)}</li>`)
        .join("");
      const scoreText = vi ? `điểm ${e(report.risk_score)} / 100` : `score ${e(report.risk_score)} of 100`;
      const summary = vi
        ? `Giao dịch: ${e(account.transaction_count)} · đối tác: ${e(account.counterparties)} · nhận ${e(formatAmount(account.total_inflow))} · gửi ${e(formatAmount(account.total_outflow))}`
        : `Transactions: ${e(account.transaction_count)} · counterparties: ${e(account.counterparties)} · received ${e(formatAmount(account.total_inflow))} · sent ${e(formatAmount(account.total_outflow))}`;
      return `<section class="acct"><h3>${e(account.account_id)} · ${e(vi ? riskLabel(report.risk_level, lang) : report.risk_level)} (${scoreText})</h3><p>${e(report.executive_summary)}</p><ul>${findings}</ul><p class="small">${summary}</p></section>`;
    })
    .join("");
  const notes = brief.notes.map((n) => `<li><span class="small">${e(formatDateTime(n.created_at))}</span><br>${e(n.body)}</li>`).join("");
  return `<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><title>${e(c.id)} ${e(c.title)}</title><style>
body{font:15px/1.5 system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1a1118}
h1,h2,h3,h4{font-family:system-ui,sans-serif;margin:1.4em 0 .3em}table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #eadde5;padding:4px 8px;text-align:left}.num{text-align:right}.small{font-size:12px;color:#594652}
.warn{color:#9a4d00}.box{border:1px solid #eadde5;background:#f7eff4;padding:.6rem 1rem;border-radius:6px}
</style></head><body>
<h1>${e(c.title)}</h1>
<p class="small">${e(c.id)} · ${e(caseStatusLabel(c.status, lang))} · ${vi ? "nguồn dữ liệu" : "data source"} ${e(c.data_source)} · ${vi ? "tạo lúc" : "report generated"} ${e(formatDateTime(brief.generated_at))}</p>
${c.description ? `<p>${e(c.description)}</p>` : ""}
${brief.dataset_matches_case ? "" : `<p class="box warn">${vi ? `Hồ sơ được mở trên bộ dữ liệu khác (${e(c.data_source)}) so với bộ đang kích hoạt (${e(brief.current_data_source)}). Số liệu bên dưới lấy từ bộ dữ liệu hiện tại.` : `This case was opened on a different dataset (${e(c.data_source)}) than the one now active (${e(brief.current_data_source)}). Figures below come from the active dataset and may not match what the analyst saw.`}</p>`}
<div class="box"><strong>${vi ? "Bắt buộc có chuyên viên thẩm định." : "Human review required."}</strong><ul>${brief.limitations.map((l) => `<li>${e(l)}</li>`).join("")}</ul></div>
<h2>${vi ? "Tài khoản đang rà soát" : "Accounts under review"}</h2>${accounts || `<p>${vi ? "Chưa chọn tài khoản nào." : "No accounts selected."}</p>`}
<h2>${vi ? "Bằng chứng" : "Evidence"}</h2>${brief.evidence.map((ev) => evidenceHtml(ev, lang)).join("") || `<p>${vi ? "Chưa thu thập bằng chứng nào." : "No evidence collected yet."}</p>`}
<h2>${vi ? "Ghi chú của chuyên viên" : "Analyst notes"}</h2>${notes ? `<ul>${notes}</ul>` : `<p>${vi ? "Không có ghi chú." : "No notes."}</p>`}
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
