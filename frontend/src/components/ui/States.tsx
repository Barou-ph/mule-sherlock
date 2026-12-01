import { CircleAlert, Info, Inbox, RefreshCw, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { ApiError, errorMessage } from "@/lib/api/client";
import { Button } from "@/components/ui/Button";
import { cn } from "@/components/ui/cn";

export function LoadingBlock({ rows = 4, label = "Loading" }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-live="polite" aria-busy="true" className="space-y-3">
      <span className="sr-only">{label}…</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton h-5" style={{ width: `${92 - ((i * 13) % 40)}%` }} />
      ))}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const hint =
    error instanceof ApiError && error.kind === "network"
      ? "Start the backend (uvicorn app.main:app --port 8000) and retry."
      : null;
  return (
    <div role="alert" className="flex items-start gap-3 rounded-lg border border-high bg-high-soft p-4 text-high">
      <CircleAlert size={20} className="mt-0.5 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">Could not load this data</p>
        <p className="mt-0.5 break-words text-sm">{errorMessage(error)}</p>
        {hint && <p className="mt-1 text-sm">{hint}</p>}
      </div>
      {onRetry && (
        <Button size="sm" onClick={onRetry} className="shrink-0">
          <RefreshCw size={14} aria-hidden="true" /> Retry
        </Button>
      )}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-line-strong px-6 py-10 text-center">
      <Inbox size={26} className="text-ink-3" aria-hidden="true" />
      <p className="font-semibold">{title}</p>
      {children && <p className="max-w-md text-sm text-ink-2">{children}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function Notice({
  tone = "info",
  title,
  children,
  className,
}: {
  tone?: "info" | "warning";
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const Icon = tone === "warning" ? TriangleAlert : Info;
  return (
    <div
      className={cn(
        "flex items-start gap-3 rounded-lg border p-3 text-sm",
        tone === "warning" ? "border-medium bg-medium-soft text-ink" : "border-line bg-surface-2 text-ink-2",
        className,
      )}
    >
      <Icon size={18} className={cn("mt-0.5 shrink-0", tone === "warning" ? "text-medium" : "text-accent")} aria-hidden="true" />
      <div className="min-w-0">
        {title && <p className="font-semibold text-ink">{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  );
}

/** Standard reminder shown wherever a score is displayed. */
export function ScoreNotice({ className }: { className?: string }) {
  return (
    <Notice className={className}>
      A risk score is an investigation-prioritization signal produced by simple rules. It is not proof that an account is
      involved in financial crime, and nothing here blocks accounts or freezes funds.
    </Notice>
  );
}
