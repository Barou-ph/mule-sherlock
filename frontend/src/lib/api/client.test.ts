import { afterEach, describe, expect, it, vi } from "vitest";
import { z } from "zod";
import { ApiError, buildUrl, describeDetail, request } from "@/lib/api/client";
import { Account } from "@/lib/api/schemas";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(impl: () => Promise<Response> | Response) {
  vi.stubGlobal("fetch", vi.fn(async () => impl()));
}
async function failure(call: Promise<unknown>): Promise<ApiError> {
  try {
    await call;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error("expected the request to fail");
}
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("buildUrl", () => {
  it("uses the configured base, prefix and skips empty params", () => {
    const url = buildUrl("/accounts", { page: 2, search: "", flag: undefined, risk_level: null, sort: "risk_score" });
    expect(url).toBe("http://127.0.0.1:8001/api/v1/accounts?page=2&sort=risk_score");
  });
  it("encodes values", () => {
    expect(buildUrl("/x", { q: "a b&c" })).toContain("q=a+b%26c");
  });
});

describe("describeDetail", () => {
  it("passes strings through", () => expect(describeDetail("Account not found")).toBe("Account not found"));
  it("summarizes FastAPI validation lists", () => {
    expect(describeDetail([{ loc: ["query", "max_hops"], msg: "Input should be less than or equal to 6" }])).toBe(
      "max_hops: Input should be less than or equal to 6",
    );
  });
  it("falls back for unknown shapes", () => expect(describeDetail(undefined)).toBe("The request was rejected."));
});

describe("request", () => {
  it("returns parsed data", async () => {
    stubFetch(() => json({ ok: true }));
    await expect(request("/x", { schema: z.object({ ok: z.boolean() }) })).resolves.toEqual({ ok: true });
  });

  it("turns a network failure into a readable error", async () => {
    stubFetch(() => Promise.reject(new TypeError("fetch failed")));
    const error = await failure(request("/x", { schema: z.unknown() }));
    expect(error).toBeInstanceOf(ApiError);
    expect(error.kind).toBe("network");
    expect(error.message).toContain("Cannot reach the Mule Sherlock API");
  });

  it("surfaces the server's detail for HTTP errors", async () => {
    stubFetch(() => json({ detail: "Account not found" }, 404));
    const error = await failure(request("/x", { schema: z.unknown() }));
    expect(error).toMatchObject({ kind: "http", status: 404, message: "Account not found" });
  });

  it("keeps a generic message when the error body is not JSON", async () => {
    stubFetch(() => new Response("boom", { status: 500 }));
    const error = await failure(request("/x", { schema: z.unknown() }));
    expect(error).toMatchObject({ kind: "http", status: 500 });
    expect(error.message).toContain("500");
  });

  it("rejects responses that break the contract instead of passing bad data on", async () => {
    stubFetch(() => json({ account_id: "A1", risk_level: "EXTREME" }));
    const error = await failure(request("/x", { schema: Account }));
    expect(error).toMatchObject({ kind: "validation" });
    expect(error.message).toContain("did not match the expected format");
  });

  it("handles 204 with a null schema", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    await expect(request("/x", { schema: z.null(), method: "DELETE" })).resolves.toBeNull();
  });

  it("sends JSON bodies with a content type", async () => {
    const spy = vi.fn(async () => json({ ok: true }));
    vi.stubGlobal("fetch", spy);
    await request("/x", { schema: z.unknown(), method: "POST", json: { a: 1 } });
    const [, init] = spy.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"a":1}');
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
  });
});
