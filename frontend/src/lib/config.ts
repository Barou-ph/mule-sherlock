/** Backend location. Set NEXT_PUBLIC_API_BASE_URL in .env.local to change it. */
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
export const API_PREFIX = "/api/v1";
