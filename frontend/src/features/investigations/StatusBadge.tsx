"use client";

import { CircleCheck, Eye, FolderOpen } from "lucide-react";
import type { CaseStatus } from "@/lib/api/schemas";
import { useI18n } from "@/lib/i18n/useLang";
import { caseStatusLabel } from "@/lib/labels";

const ICONS = { open: FolderOpen, in_review: Eye, closed: CircleCheck } as const;

export function StatusBadge({ status }: { status: CaseStatus }) {
  const { lang } = useI18n();
  const Icon = ICONS[status];
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-xs font-semibold text-ink-2">
      <Icon size={13} aria-hidden="true" /> {caseStatusLabel(status, lang)}
    </span>
  );
}
