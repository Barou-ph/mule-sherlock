"use client";

import { Database, FolderSearch, LayoutDashboard, Network, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/components/ui/cn";
import { DatasetBadge } from "@/components/layout/DatasetBadge";
import { ThemeToggle } from "@/components/layout/ThemeToggle";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/data", label: "Data", icon: Database },
  { href: "/accounts", label: "Suspicious accounts", icon: ShieldAlert },
  { href: "/network", label: "Network explorer", icon: Network },
  { href: "/investigations", label: "Investigations", icon: FolderSearch },
];

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="no-print flex shrink-0 flex-col border-b border-line bg-surface lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:border-b-0 lg:border-r">
      <div className="flex items-center justify-between gap-3 px-4 py-3 lg:block lg:px-5 lg:pb-4 lg:pt-6">
        <Link href="/" className="block">
          <span className="block font-serif text-2xl font-semibold leading-none">Mule Sherlock</span>
          <span className="mt-1 hidden text-sm italic text-ink-2 lg:block">Every transaction leaves a clue.</span>
        </Link>
        <div className="lg:hidden">
          <ThemeToggle />
        </div>
      </div>

      <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-2 lg:flex-1 lg:flex-col lg:gap-0.5 lg:overflow-visible lg:pb-0">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex shrink-0 items-center gap-2.5 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active ? "bg-accent-soft text-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
              )}
            >
              <Icon size={17} aria-hidden="true" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="hidden space-y-3 border-t border-line p-4 lg:block">
        <DatasetBadge />
        <ThemeToggle />
        <p className="text-xs leading-snug text-ink-3">
          Research and demonstration system. Risk scores prioritize review; they are not proof of wrongdoing.
        </p>
      </div>
    </aside>
  );
}
