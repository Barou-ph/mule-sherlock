"use client";

import { CircleCheck, ShieldAlert, TriangleAlert } from "lucide-react";
import type { RiskLevel } from "@/lib/api/schemas";
import { useI18n } from "@/lib/i18n/useLang";
import { RISK_META, riskLabel } from "@/lib/risk";
import { cn } from "@/components/ui/cn";

const ICONS = { HIGH: ShieldAlert, MEDIUM: TriangleAlert, LOW: CircleCheck } as const;

/** Level is always conveyed by icon and words, never by color alone. */
export function RiskBadge({ level, className }: { level: RiskLevel; className?: string }) {
  const { lang } = useI18n();
  const meta = RISK_META[level];
  const Icon = ICONS[level];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-current/15 px-2.5 py-0.5 text-xs font-semibold transition-transform duration-150 hover:scale-[1.03]",
        meta.soft,
        meta.text,
        className,
      )}
    >
      {level === "HIGH" && (
        <span className="animate-pulse-dot inline-block h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      )}
      <Icon size={13} aria-hidden="true" />
      {riskLabel(level, lang)}
    </span>
  );
}

export function RiskScore({ score, level }: { score: number; level: RiskLevel }) {
  const { t } = useI18n();
  const meta = RISK_META[level];
  return (
    <div className={cn("flex items-center gap-2", meta.text)} title={t.common.scoreOf100(score)}>
      <span className="tabular w-7 text-right font-semibold">{score}</span>
      <span className="h-1.5 w-16 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <span
          className="block h-full rounded-full bg-current transition-all duration-500 ease-out"
          style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
        />
      </span>
    </div>
  );
}
