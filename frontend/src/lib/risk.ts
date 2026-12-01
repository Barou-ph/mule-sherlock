import type { RiskLevel } from "@/lib/api/schemas";

export const RISK_LEVELS: RiskLevel[] = ["HIGH", "MEDIUM", "LOW"];

export const RISK_META: Record<RiskLevel, { label: string; text: string; soft: string; hex: { light: string; dark: string } }> = {
  HIGH: { label: "High risk", text: "text-high", soft: "bg-high-soft", hex: { light: "#b42318", dark: "#ff9b90" } },
  MEDIUM: { label: "Medium risk", text: "text-medium", soft: "bg-medium-soft", hex: { light: "#8a4b00", dark: "#f0b45a" } },
  LOW: { label: "Low risk", text: "text-low", soft: "bg-low-soft", hex: { light: "#146c43", dark: "#67d79f" } },
};
