import { titleCase } from "@/lib/format";

/** Readable names for rule codes. Descriptions come from the API, not from here. */
const FLAG_LABELS: Record<string, string> = {
  HIGH_FAN_IN_AND_FAN_OUT: "High fan-in and fan-out",
  HIGH_PASS_THROUGH_RATIO: "High pass-through ratio",
  HIGH_TRANSACTION_ACTIVITY: "High transaction activity",
  ELEVATED_TRANSACTION_ACTIVITY: "Elevated transaction activity",
  MANY_COUNTERPARTIES: "Many counterparties",
  ELEVATED_COUNTERPARTIES: "Elevated counterparties",
  NO_STRONG_RULE_SIGNAL: "No strong rule signal",
};

export const flagLabel = (code: string) => FLAG_LABELS[code] ?? titleCase(code);

export const CASE_STATUS_LABELS = { open: "Open", in_review: "In review", closed: "Closed" } as const;
