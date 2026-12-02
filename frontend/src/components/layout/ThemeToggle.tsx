"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme, type Theme } from "@/lib/hooks/useTheme";

export function ThemeToggle() {
  const theme = useTheme();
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
      className="inline-flex h-8 items-center gap-2 rounded-md border border-line-strong px-2.5 text-sm text-ink-2 hover:bg-surface-2 hover:text-ink"
      aria-label={`Switch to ${next} theme`}
    >
      {theme === "dark" ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
      <span className="hidden lg:inline">{theme === "dark" ? "Light theme" : "Dark theme"}</span>
    </button>
  );
}
