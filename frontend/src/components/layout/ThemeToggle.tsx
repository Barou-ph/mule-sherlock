"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme, type Theme } from "@/lib/hooks/useTheme";
import { useI18n } from "@/lib/i18n/useLang";

export function ThemeToggle() {
  const theme = useTheme();
  const { t } = useI18n();
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        try {
          localStorage.setItem("ms-theme", next);
        } catch {
          /* private mode: the choice just lasts for this page */
        }
      }}
      className="inline-flex h-8 items-center gap-2 rounded-lg border border-line-strong bg-surface px-2.5 text-sm text-ink-2 transition-all duration-150 hover:border-accent/40 hover:bg-surface-2 hover:text-ink active:scale-[0.98]"
      aria-label={theme === "dark" ? t.theme.ariaLight : t.theme.ariaDark}
    >
      {theme === "dark" ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
      <span className="hidden lg:inline">{theme === "dark" ? t.theme.toLight : t.theme.toDark}</span>
    </button>
  );
}
