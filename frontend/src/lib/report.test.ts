import { describe, expect, it } from "vitest";
import type { CaseBrief } from "@/lib/api/schemas";
import { buildReportHtml, escapeHtml } from "@/lib/report";

const brief = (overrides: Partial<CaseBrief> = {}): CaseBrief => ({
  investigation: { id: "INV-0001", title: "Case <b>one</b>", description: "", status: "open", data_source: "demo", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" },
  generated_at: "2026-01-02T00:00:00Z",
  current_data_source: "demo",
  dataset_matches_case: true,
  accounts: [],
  evidence: [],
  notes: [{ id: 1, body: '<script>alert("x")</script> & more', created_at: "2026-01-01T00:00:00Z" }],
  limitations: ["Not proof."],
  human_review_required: true,
  ...overrides,
});

describe("escapeHtml", () => {
  it("escapes the five HTML-significant characters", () => {
    expect(escapeHtml(`<a href="x">&'</a>`)).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;");
  });
});

describe("buildReportHtml", () => {
  it("never lets note or title text become markup", () => {
    const html = buildReportHtml(brief());
    expect(html).not.toContain("<script>");
    expect(html).not.toContain("<b>one</b>");
    expect(html).toContain("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; more");
    expect(html).toContain("Case &lt;b&gt;one&lt;/b&gt;");
  });
  it("states that human review is required and lists the limitations", () => {
    const html = buildReportHtml(brief());
    expect(html).toContain("Human review required");
    expect(html).toContain("Not proof.");
  });
  it("warns when the dataset changed since the case was opened", () => {
    const html = buildReportHtml(brief({ dataset_matches_case: false, current_data_source: "uploaded_ds_1" }));
    expect(html).toContain("different dataset");
    expect(html).toContain("uploaded_ds_1");
  });
  it("flags evidence that no longer exists and adds the path caveat", () => {
    const html = buildReportHtml(brief({
      evidence: [{ evidence_id: "INV-0001-EV001", kind: "path", transaction_ids: ["T9"], note: null, added_at: "2026-01-01T00:00:00Z", transactions: [], missing_transaction_ids: ["T9"] }],
    }));
    expect(html).toContain("Not found in the current dataset: T9");
    expect(html).toContain("does not show that the same funds moved");
  });
  it("includes no scripts or external resources", () => {
    const html = buildReportHtml(brief());
    expect(html).not.toMatch(/<script|<link|src=|http:\/\//i);
  });
});
