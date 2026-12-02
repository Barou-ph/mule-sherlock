import type { RiskLevel } from "@/lib/api/schemas";
import { TRANSLATIONS, type Lang } from "@/lib/i18n/translations";

export const RISK_LEVELS: RiskLevel[] = ["HIGH", "MEDIUM", "LOW"];

export const RISK_META: Record<RiskLevel, { label: string; text: string; soft: string; hex: { light: string; dark: string } }> = {
  HIGH: { label: "High risk", text: "text-high", soft: "bg-high-soft", hex: { light: "#c81e1e", dark: "#ff8f8f" } },
  MEDIUM: { label: "Medium risk", text: "text-medium", soft: "bg-medium-soft", hex: { light: "#9a4d00", dark: "#f6bd60" } },
  LOW: { label: "Low risk", text: "text-low", soft: "bg-low-soft", hex: { light: "#146c43", dark: "#5ee0a4" } },
};

export function riskLabel(level: RiskLevel, lang: Lang = "en"): string {
  return TRANSLATIONS[lang].risk[level];
}
