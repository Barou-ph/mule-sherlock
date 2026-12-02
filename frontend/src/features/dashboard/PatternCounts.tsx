import Link from "next/link";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/States";
import type { Summary } from "@/lib/api/schemas";
import { formatInt } from "@/lib/format";
import { flagLabel } from "@/lib/labels";

export function PatternCounts({ summary }: { summary: Summary }) {
  const rows = Object.entries(summary.flag_counts)
    .filter(([code]) => code !== "NO_STRONG_RULE_SIGNAL")
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const max = Math.max(1, ...rows.map(([, n]) => n));
  return (
    <Card title="Triggered patterns" description="Accounts that triggered each rule. One account can trigger several. Select a rule to list those accounts.">
      {rows.length === 0 ? (
        <EmptyState title="No rule was triggered">No account in this dataset triggered a pattern rule.</EmptyState>
      ) : (
        <ul className="space-y-3">
          {rows.map(([code, count]) => (
            <li key={code}>
              <Link href={`/accounts?flag=${encodeURIComponent(code)}`} className="group block rounded-lg p-1.5 -mx-1.5 transition-colors hover:bg-surface-2">
                <span className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="font-medium transition-colors group-hover:text-accent">{flagLabel(code)}</span>
                  <span className="tabular font-semibold">{formatInt(count)}</span>
                </span>
                <span className="mt-1.5 block h-2 overflow-hidden rounded-full bg-surface-2" aria-hidden="true">
                  <span
                    className="block h-full rounded-full transition-all duration-500 ease-out group-hover:brightness-110"
                    style={{
                      width: `${(count / max) * 100}%`,
                      background: "linear-gradient(90deg, var(--accent) 0%, var(--series-1) 65%, var(--series-2) 100%)",
                    }}
                  />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
