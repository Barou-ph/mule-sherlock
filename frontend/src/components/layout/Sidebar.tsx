"use client";

import { Database, FolderSearch, LayoutDashboard, Network, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/components/ui/cn";
import { DatasetBadge } from "@/components/layout/DatasetBadge";
import { LangToggle } from "@/components/layout/LangToggle";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { useI18n } from "@/lib/i18n/useLang";

const NAV = [
  { href: "/", key: "dashboard", icon: LayoutDashboard },
  { href: "/data", key: "data", icon: Database },
  { href: "/accounts", key: "accounts", icon: ShieldAlert },
  { href: "/network", key: "network", icon: Network },
  { href: "/investigations", key: "investigations", icon: FolderSearch },
] as const;

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();
  const { t } = useI18n();
  return (
    <aside className="no-print flex shrink-0 flex-col border-b border-line bg-surface/95 backdrop-blur-sm lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:border-b-0 lg:border-r">
      <div className="flex items-center justify-between gap-3 px-4 pb-3 pt-4 lg:block lg:px-5 lg:pb-4 lg:pt-7">
        <Link href="/" className="group block">
          <div className="flex items-center gap-2.5">
            <span
              className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#a50064] to-[#d82d8b] text-white shadow-sm transition-transform duration-200 group-hover:scale-105"
              aria-hidden="true"
            >
              <ShieldAlert size={19} strokeWidth={2.2} />
            </span>
            <div className="min-w-0">
              <span className="block font-serif text-xl font-bold leading-none tracking-tight">
                Mule <span className="momo-gradient-text">Sherlock</span>
              </span>
              <span className="mt-1 inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-accent">
                {t.brand.trackBadge}
              </span>
            </div>
          </div>
          <span className="mt-2 hidden text-xs text-ink-2 lg:block">{t.brand.tagline}</span>
        </Link>
        <div className="flex items-center gap-1.5 lg:hidden">
          <LangToggle />
          <ThemeToggle />
        </div>
      </div>

      <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-2 lg:flex-1 lg:flex-col lg:gap-1 lg:overflow-visible lg:pb-0">
        {NAV.map(({ href, key, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "group relative flex shrink-0 items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-all duration-150",
                active
                  ? "bg-accent-soft text-accent shadow-xs"
                  : "text-ink-2 hover:translate-x-0.5 hover:bg-surface-2 hover:text-ink",
              )}
            >
              {active && (
                <span
                  className="hidden h-4 w-1 rounded-full bg-gradient-to-b from-[#a50064] to-[#d82d8b] lg:block"
                  aria-hidden="true"
                />
              )}
              <Icon size={17} className="transition-transform duration-150 group-hover:scale-110" aria-hidden="true" />
              {t.nav[key]}
            </Link>
          );
        })}
      </nav>

      <div className="hidden space-y-3 border-t border-line p-4 lg:block">
        <DatasetBadge />
        <div className="flex flex-wrap items-center gap-2">
          <ThemeToggle />
          <LangToggle />
        </div>
        <p className="text-xs leading-snug text-ink-3">{t.brand.disclaimer}</p>
      </div>
    </aside>
  );
}
