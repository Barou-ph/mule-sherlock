import { titleCase } from "@/lib/format";

/** Readable names for rule codes. Descriptions come from the API, not from here. */
const FLAG_LABELS: Record<string, string> = {
  FAN_IN: "Many senders",
  FAN_OUT: "Many recipients",
  MANY_COUNTERPARTIES: "Many counterparties",
  RAPID_PASS_THROUGH: "Rapid pass-through",
  CIRCULAR_FLOW: "Circular flow",
  BURST_ACTIVITY: "Burst of activity",
  SUSPICIOUS_CLUSTER: "Linked to flagged accounts",
  SOURCE_SUSPICIOUS: "Suspicious in source data",
  SOURCE_FRAUD: "Fraud flag in source data",
  NO_STRONG_RULE_SIGNAL: "No pattern triggered",
};

export const flagLabel = (code: string) => FLAG_LABELS[code] ?? titleCase(code);

export const CASE_STATUS_LABELS = { open: "Open", in_review: "In review", closed: "Closed" } as const;
