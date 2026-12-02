import type { ReactNode } from "react";
import { cn } from "@/components/ui/cn";

/** Lightweight disclosure menu built on <details>, so it is keyboard and screen-reader friendly. */
export function Popover({ label, children, align = "right", className }: { label: ReactNode; children: ReactNode; align?: "left" | "right"; className?: string }) {
  return (
    <details className={cn("relative", className)}>
      <summary className="inline-flex h-8 cursor-pointer list-none items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 text-sm font-medium text-ink hover:bg-surface-2 [&::-webkit-details-marker]:hidden">
        {label}
      </summary>
      <div className={cn("absolute z-30 mt-1 rounded-lg border border-line-strong bg-surface p-3 shadow-lg", align === "right" ? "right-0" : "left-0")}>{children}</div>
    </details>
  );
}
