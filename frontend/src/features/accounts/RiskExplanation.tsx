import { Card } from "@/components/ui/Card";
import { RiskBadge } from "@/components/ui/Risk";
import type { AccountReport } from "@/lib/api/schemas";
import { flagLabel } from "@/lib/labels";

const SEVERITY_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };

export function RiskExplanation({ report }: { report: AccountReport }) {
  const findings = [...report.findings].sort((a, b) => (SEVERITY_ORDER[a.severity] ?? 9) - (SEVERITY_ORDER[b.severity] ?? 9));
  return (
    <Card title="Why this account was scored" description="Every point of the score comes from a rule that fired on this account's own transactions.">
      <div className="flex flex-wrap items-center gap-3">
        <span className="tabular font-serif text-5xl font-semibold leading-none">{report.risk_score}</span>
        <div>
          <p className="text-sm text-ink-2">out of 100</p>
          <RiskBadge level={report.risk_level} />
        </div>
      </div>
      <p className="mt-3 text-ink-2">{report.executive_summary}</p>

      <h3 className="mt-5 text-base font-semibold">Rules that fired</h3>
      <ul className="mt-2 divide-y divide-line rounded-lg border border-line">
        {findings.map((f) => (
          <li key={f.code} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 px-3 py-2.5">
            <span className="font-medium">{flagLabel(f.code)}</span>
            <span className="rounded bg-surface-2 px-1.5 py-0.5 text-xs text-ink-2">{f.severity} severity</span>
            <span className="basis-full text-sm text-ink-2">{f.description}</span>
          </li>
        ))}
      </ul>

      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <div>
          <h3 className="text-base font-semibold">What this does not show</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-2">
            {report.limitations.map((l) => <li key={l}>{l}</li>)}
          </ul>
        </div>
        <div>
          <h3 className="text-base font-semibold">Suggested next steps for a reviewer</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-2">
            {report.recommended_actions.map((l) => <li key={l}>{l}</li>)}
          </ul>
        </div>
      </div>
    </Card>
  );
}
