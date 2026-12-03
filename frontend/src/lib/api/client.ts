/**
 * The only place that talks to the backend. All requests go through `request`,
 * which builds the URL from the environment, handles errors uniformly and
 * validates every response against a zod schema.
 */
import type { ZodType } from "zod";
import { API_BASE_URL, API_PREFIX } from "@/lib/config";

export type ApiErrorKind = "network" | "http" | "validation";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  constructor(kind: ApiErrorKind, message: string, status: number | null = null) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }
}

export type Params = Record<string, string | number | boolean | null | undefined>;

export function buildUrl(path: string, params?: Params): string {
  const url = new URL(`${API_BASE_URL}${API_PREFIX}${path}`, API_BASE_URL ? undefined : "http://localhost");
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    url.searchParams.set(key, String(value));
  }
  return API_BASE_URL ? url.toString() : `${url.pathname}${url.search}`;
}

/** FastAPI sends {detail: string} or {detail: [{loc, msg}, ...]}. */
export function describeDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        if (d && typeof d === "object" && "msg" in d) {
          const loc = Array.isArray((d as { loc?: unknown[] }).loc)
            ? (d as { loc: unknown[] }).loc.filter((p) => p !== "query" && p !== "body").join(".")
            : "";
          return loc ? `${loc}: ${String((d as { msg: unknown }).msg)}` : String((d as { msg: unknown }).msg);
        }
        return JSON.stringify(d);
      })
      .join("; ");
  }
  return "The request was rejected.";
}

interface RequestOptions<T> {
  schema: ZodType<T>;
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  params?: Params;
  json?: unknown;
  form?: FormData;
  signal?: AbortSignal;
}

export async function request<T>(path: string, opts: RequestOptions<T>): Promise<T> {
  const { schema, method = "GET", params, json, form, signal } = opts;
  let response: Response;
  try {
    response = await fetch(buildUrl(path, params), {
      method,
      signal,
      headers: json !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: form ?? (json !== undefined ? JSON.stringify(json) : undefined),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(
      "network",
      API_BASE_URL
        ? `Cannot reach the Mule Sherlock API at ${API_BASE_URL}. Check that the backend is running and that NEXT_PUBLIC_API_BASE_URL is correct.`
        : "Cannot reach the Mule Sherlock API. Please try again shortly.",
    );
  }

  if (!response.ok) {
    let message = `The API answered with status ${response.status}.`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (body?.detail !== undefined) message = describeDetail(body.detail);
    } catch {
      /* non-JSON error body: keep the generic message */
    }
    throw new ApiError("http", message, response.status);
  }

  if (response.status === 204) return schema.parse(null);
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError("validation", "The API returned a response that is not valid JSON.", response.status);
  }
  const parsed = schema.safeParse(payload);
  if (!parsed.success) {
    const first = parsed.error.issues[0];
    const where = first ? first.path.join(".") || "(root)" : "(unknown)";
    throw new ApiError(
      "validation",
      `The API response did not match the expected format (at ${where}: ${first?.message ?? "invalid"}). The frontend and backend may be out of sync.`,
      response.status,
    );
  }
  return parsed.data;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong.";
}
