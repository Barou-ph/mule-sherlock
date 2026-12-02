import { describe, expect, it } from "vitest";
import { flagLabel } from "@/lib/labels";
import { formatAmount } from "@/lib/format";

describe("labels and amounts", () => {
  it("names the current rule codes", () => {
    expect(flagLabel("RAPID_PASS_THROUGH")).toBe("Rapid pass-through");
    expect(flagLabel("SOME_NEW_RULE")).toBe("Some new rule");
  });
  it("shows a dash when an amount is unknown", () => {
    expect(formatAmount(null)).toBe("—");
    expect(formatAmount(1234.5)).toContain("1,234");
  });
});
