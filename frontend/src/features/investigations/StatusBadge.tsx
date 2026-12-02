import { CircleCheck, Eye, FolderOpen } from "lucide-react";
import type { CaseStatus } from "@/lib/api/schemas";
import { CASE_STATUS_LABELS } from "@/lib/labels";

const ICONS = { open: FolderOpen, in_review: Eye, closed: CircleCheck } as const;

export function StatusBadge({ status }: { status: CaseStatus }) {
  const Icon = ICONS[status];
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-xs font-semibold text-ink-2">
      <Icon size={13} aria-hidden="true" /> {CASE_STATUS_LABELS[status]}
    </span>
  );
}
