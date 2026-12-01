const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");

if (!API_BASE && typeof window !== "undefined") {
  console.warn("NEXT_PUBLIC_API_BASE_URL is not configured.");
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_BASE) throw new Error("NEXT_PUBLIC_API_BASE_URL is not configured");
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `API request failed (${response.status})`);
  }
  return body as T;
}

export type Account = {
  account_id: string; customer_id: string; risk_score: number;
  risk_level: "HIGH" | "MEDIUM" | "LOW"; transaction_count: number;
  counterparties: number; flags: string[]; data_source: string;
  total_inflow: number | null; total_outflow: number | null;
  account_type?: string; account_status?: string; currency?: string;
  source_alert_count?: number; source_alert_types?: string[];
  source_sar_flag?: boolean; source_alert_is_sar?: boolean; prior_sar_flag?: boolean;
};
export type Network = {
  account_id: string; directed: boolean; nodes: Array<{
    id: string; label: string; risk_score: number; risk_level: string; is_focus: boolean;
  }>; edges: Array<{
    source: string; target: string; amount: number; transaction_count: number;
    transaction_ids: string[];
  }>; note: string | null;
};
export type AIInvestigation = {
  account_id: string; question: string; answer: string; risk_score: number;
  risk_level: string; key_findings: Array<{
    title: string; explanation: string; evidence_transaction_ids: string[];
    confidence_label: string;
  }>; recommended_actions: string[]; limitations: string[];
  evidence_transaction_ids: string[]; model: string; ai_generated: boolean;
};

export const api = {
  health: () => request<Record<string, unknown>>("/api/v1/health"),
  summary: () => request<Record<string, unknown>>("/api/v1/dashboard/summary"),
  accounts: (query = "") => request<{items: Account[]; total: number; page: number; page_size: number}>(`/api/v1/accounts${query}`),
  account: (id: string) => request<Account>(`/api/v1/accounts/${encodeURIComponent(id)}`),
  transactions: (id: string) => request<{items: Array<Record<string, unknown>>; total: number}>(`/api/v1/accounts/${encodeURIComponent(id)}/transactions`),
  network: (id: string) => request<Network>(`/api/v1/accounts/${encodeURIComponent(id)}/network`),
  report: (id: string) => request<Record<string, unknown>>(`/api/v1/investigations/${encodeURIComponent(id)}/report`, { method: "POST" }),
  ask: (id: string, question: string) => request<AIInvestigation>(`/api/v1/investigations/${encodeURIComponent(id)}/ask`, {
    method: "POST", body: JSON.stringify({ question }),
  }),
  aiReport: (id: string) => request<Record<string, unknown>>(`/api/v1/investigations/${encodeURIComponent(id)}/report/ai`, { method: "POST" }),
};
