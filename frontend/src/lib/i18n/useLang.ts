"use client";

import { useSyncExternalStore } from "react";
import { TRANSLATIONS, type Lang, type Translations } from "@/lib/i18n/translations";

function readLang(): Lang {
  if (typeof document === "undefined") return "vi";
  const stamped = document.documentElement.dataset.lang;
  if (stamped === "vi" || stamped === "en") return stamped;
  try {
    const saved = localStorage.getItem("ms-lang");
    if (saved === "vi" || saved === "en") return saved;
  } catch {
    /* private mode */
  }
  return "vi";
}

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
  return () => observer.disconnect();
}

export function setLang(next: Lang) {
  document.documentElement.dataset.lang = next;
  document.documentElement.lang = next;
  try {
    localStorage.setItem("ms-lang", next);
  } catch {
    /* private mode */
  }
}

export function useLang(): Lang {
  return useSyncExternalStore(subscribe, readLang, () => "vi" as Lang);
}

export function useI18n(): { lang: Lang; t: Translations; setLang: typeof setLang } {
  const lang = useLang();
  return { lang, t: TRANSLATIONS[lang], setLang };
}
