"use client";

import { Languages } from "lucide-react";
import { cn } from "@/components/ui/cn";
import { useI18n } from "@/lib/i18n/useLang";

export function LangToggle() {
  const { lang, setLang, t } = useI18n();
  return (
    <div
      role="group"
      aria-label={t.langToggle.label}
      className="inline-flex h-8 items-center gap-1 rounded-lg border border-line-strong bg-surface p-0.5 text-xs font-medium"
    >
      <Languages size={14} className="ml-1.5 hidden text-ink-3 sm:inline" aria-hidden="true" />
      <button
        type="button"
        onClick={() => setLang("vi")}
        aria-pressed={lang === "vi"}
        className={cn(
          "h-6 rounded-md px-2 transition-colors",
          lang === "vi" ? "bg-accent text-accent-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
        )}
      >
        VI
      </button>
      <button
        type="button"
        onClick={() => setLang("en")}
        aria-pressed={lang === "en"}
        className={cn(
          "h-6 rounded-md px-2 transition-colors",
          lang === "en" ? "bg-accent text-accent-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
        )}
      >
        EN
      </button>
    </div>
  );
}
