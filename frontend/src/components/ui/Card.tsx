import type { ReactNode } from "react";
import { cn } from "@/components/ui/cn";

export function Card({
  title,
  description,
  action,
  children,
  className,
  bodyClassName,
  as: Tag = "section",
}: {
  title?: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
  as?: "section" | "div" | "article";
}) {
  return (
    <Tag className={cn("momo-card min-w-0 rounded-xl border border-line bg-surface", className)}>
      {(title || action) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
          <div className="min-w-0">
            {title && <h2 className="text-lg font-semibold leading-tight">{title}</h2>}
            {description && <p className="mt-0.5 text-sm text-ink-2">{description}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={cn("p-4", bodyClassName)}>{children}</div>
    </Tag>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  back,
  badge,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  back?: ReactNode;
  badge?: ReactNode;
}) {
  return (
    <div className="animate-fade-up mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {back && <div className="mb-1 text-sm">{back}</div>}
        {badge && <div className="mb-2">{badge}</div>}
        <h1 className="text-3xl font-bold leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-ink-2">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({
  label,
  value,
  hint,
  className,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("momo-stat-card rounded-xl border border-line bg-surface px-4 py-3.5", className)}>
      <dt className="text-sm font-medium text-ink-2">{label}</dt>
      <dd className="mt-1">
        <span className="tabular block text-2xl font-bold leading-tight tracking-tight">{value}</span>
        {hint && <span className="mt-1 block break-words text-xs text-ink-3">{hint}</span>}
      </dd>
    </div>
  );
}
