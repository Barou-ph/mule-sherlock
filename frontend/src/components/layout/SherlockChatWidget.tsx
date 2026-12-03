"use client";

import { Bot, MessageSquareText, X } from "lucide-react";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { Account } from "@/lib/api/schemas";
import { useI18n } from "@/lib/i18n/useLang";

const SherlockChatPanel = dynamic(() => import("@/features/ai/SherlockChatPanel").then((module) => module.SherlockChatPanel));

function extractAccountId(pathname: string): string | null {
  const match = pathname.match(/^\/accounts\/([^/]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export function SherlockChatWidget() {
  const { t } = useI18n();
  const pathname = usePathname();
  const routeAccountId = extractAccountId(pathname);

  const [open, setOpen] = useState(false);
  const [scope, setScope] = useState({ routeAccountId, accountId: routeAccountId });
  const selectedAccountId = scope.routeAccountId === routeAccountId ? scope.accountId : routeAccountId;
  const [topAccounts, setTopAccounts] = useState<Account[]>([]);

  if (scope.routeAccountId !== routeAccountId) {
    setScope({ routeAccountId, accountId: routeAccountId });
  }

  // Load top high-risk accounts for the quick context selector when chat opens
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    api.accounts({ sort: "risk_score", order: "desc", page: 1, page_size: 12 })
      .then((res) => {
        if (!cancelled) setTopAccounts(res.items);
      })
      .catch(() => {
        /* ignore if API unavailable */
      });
    return () => {
      cancelled = true;
    };
  }, [open]);

  return (
    <div className="no-print fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3">
      {open && (
        <section
          aria-label={t.copilot.title}
          className="flex h-[min(600px,calc(100vh-6rem))] w-[min(440px,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-[0_18px_48px_-10px_rgba(165,0,100,0.28)] animate-fade-up"
        >
          <header className="flex items-center justify-between gap-2 bg-gradient-to-r from-[#8c0055] via-[#a50064] to-[#d82d8b] px-4 py-3 text-white">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-white/15">
                <Bot size={18} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <h2 className="truncate text-sm font-bold leading-tight">{t.copilot.title}</h2>
                <p className="truncate text-[11px] text-white/80">
                  {selectedAccountId ? selectedAccountId : t.copilot.scopeOverview}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label={t.copilot.closeAria}
              className="grid h-7 w-7 shrink-0 place-items-center rounded-lg text-white/85 transition-colors hover:bg-white/20 hover:text-white"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </header>

          <div className="min-h-0 flex-1 p-3">
            <SherlockChatPanel
              compact
              accountId={selectedAccountId}
              accountOptions={topAccounts}
              onAccountChange={(accountId) => setScope({ routeAccountId, accountId })}
            />
          </div>
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={t.copilot.fabLabel}
        className="group inline-flex items-center gap-2.5 rounded-full bg-gradient-to-r from-[#a50064] to-[#d82d8b] px-4 py-3 text-sm font-semibold text-white shadow-[0_10px_28px_-6px_rgba(165,0,100,0.6)] transition-all duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_32px_-6px_rgba(216,45,139,0.65)] active:translate-y-0"
      >
        {open ? (
          <X size={18} aria-hidden="true" />
        ) : (
          <MessageSquareText size={18} className="transition-transform duration-200 group-hover:scale-110" aria-hidden="true" />
        )}
        <span>{t.copilot.fabLabel}</span>
      </button>
    </div>
  );
}
