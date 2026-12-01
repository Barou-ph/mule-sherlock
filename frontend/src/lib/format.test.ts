import { describe, expect, it } from "vitest";
import { formatDateTime, formatDuration, titleCase, toUtcIso } from "@/lib/format";

describe("format", () => {
  it("shows timestamps in UTC regardless of the machine zone", () => {
    expect(formatDateTime("2026-01-07T14:01:08Z")).toBe("07 Jan 2026, 14:01 UTC");
    expect(formatDateTime(null)).toBe("—");
    expect(formatDateTime("garbage")).toBe("—");
  });
  it("formats durations compactly", () => {
    expect(formatDuration(0)).toBe("0 s");
    expect(formatDuration(45)).toBe("45 s");
    expect(formatDuration(7500)).toBe("2 h 5 min");
    expect(formatDuration(90000)).toBe("1 d 1 h");
  });
  it("turns date inputs into UTC bounds", () => {
    expect(toUtcIso("2026-02-03")).toBe("2026-02-03T00:00:00Z");
    expect(toUtcIso("2026-02-03", true)).toBe("2026-02-03T23:59:59Z");
    expect(toUtcIso("")).toBeUndefined();
  });
  it("makes rule codes readable", () => expect(titleCase("HIGH_PASS_THROUGH")).toBe("High pass through"));
  it("keeps acronyms upper-case", () => {
    expect(titleCase("API")).toBe("API");
    expect(titleCase("ATM")).toBe("ATM");
    expect(titleCase("MOBILE")).toBe("Mobile");
  });
});
