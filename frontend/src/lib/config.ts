/** Backend location. Set NEXT_PUBLIC_API_BASE_URL in .env.local to change it. */
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
export const API_PREFIX = "/api/v1";

/** Address of a stored report in the given format. Opened by the browser directly, not through `request`. */
export const reportUrl = (reportId: string, format: "json" | "html") =>
  `${API_BASE_URL}${API_PREFIX}/reports/${encodeURIComponent(reportId)}?format=${format}`;
