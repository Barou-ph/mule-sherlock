import { z } from "zod";
import { request, type Params } from "@/lib/api/client";
import * as S from "@/lib/api/schemas";

type Sig = { signal?: AbortSignal };

export interface AccountQuery {
  risk_level?: S.RiskLevel | "";
  search?: string;
  flag?: string;
  sort?: string;
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface NetworkQuery {
  max_nodes?: number;
  start?: string;
  end?: string;
  min_amount?: number | string;
  max_amount?: number | string;
}

export interface TransactionQuery {
  account_id?: string;
  counterparty_id?: string;
  source_account_id?: string;
  destination_account_id?: string;
  start?: string;
  end?: string;
  min_amount?: number | string;
  max_amount?: number | string;
  sort?: "timestamp" | "amount";
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface PathQuery {
  source: string;
  target: string;
  window_hours?: number;
  max_hops?: number;
  min_amount?: number | string;
  max_paths?: number;
}

export const api = {
  health: (o: Sig = {}) => request("/health", { schema: S.Health, ...o }),
  summary: (o: Sig = {}) => request("/dashboard/summary", { schema: S.Summary, ...o }),
  timeseries: (bucket: "day" | "week", o: Sig = {}) =>
    request("/dashboard/timeseries", { schema: S.Timeseries, params: { bucket }, ...o }),

  accounts: (q: AccountQuery, o: Sig = {}) =>
    request("/accounts", { schema: S.AccountPage, params: q as Params, ...o }),
  account: (id: string, o: Sig = {}) =>
    request(`/accounts/${encodeURIComponent(id)}`, { schema: S.Account, ...o }),
  accountReport: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/report`, { schema: S.AccountReport, method: "POST", ...o }),
  askAccount: (id: string, question: string, o: Sig & { language?: "vi" | "en" } = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/ask`, { schema: S.AIInvestigation, method: "POST", json: { question, language: o.language }, signal: o.signal }),
  askOverview: (question: string, o: Sig & { language?: "vi" | "en" } = {}) =>
    request("/ai/ask", { schema: S.AIInvestigation, method: "POST", json: { question, language: o.language }, signal: o.signal }),
  aiReport: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/report/ai`, { schema: S.AIReport, method: "POST", ...o }),
  aiStatus: (o: Sig = {}) => request("/meta/ai-status", { schema: S.AIStatus, ...o }),
  accountRisk: (id: string, o: Sig = {}) =>
    request(`/accounts/${encodeURIComponent(id)}/risk`, { schema: S.AccountRisk, ...o }),
  createReport: (accountId: string, investigationId?: string, o: Sig = {}) =>
    request("/reports", {
      schema: S.ReportCreated,
      method: "POST",
      json: { account_id: accountId, ...(investigationId ? { investigation_id: investigationId } : {}) },
      ...o,
    }),
  accountNetwork: (id: string, q: NetworkQuery, o: Sig = {}) =>
    request(`/accounts/${encodeURIComponent(id)}/network`, { schema: S.Network, params: q as Params, ...o }),
  networkOverview: (q: NetworkQuery & { seed_count?: number }, o: Sig = {}) =>
    request("/network/overview", { schema: S.Network, params: q as Params, ...o }),
  transactions: (q: TransactionQuery, o: Sig = {}) =>
    request("/transactions", { schema: S.TransactionPage, params: q as Params, ...o }),
  paths: (q: PathQuery, o: Sig = {}) =>
    request("/paths", { schema: S.PathsResult, params: q as unknown as Params, ...o }),

  datasets: (o: Sig = {}) => request("/datasets", { schema: S.DatasetList, ...o }),
  quality: (o: Sig = {}) => request("/dataset/quality", { schema: S.ActiveQuality, ...o }),
  validateUpload: (accounts: File, transactions: File, o: Sig = {}) =>
    request("/datasets/validate", { schema: S.ValidationResult, method: "POST", form: uploadForm(accounts, transactions), ...o }),
  createDataset: (name: string, accounts: File, transactions: File, o: Sig = {}) =>
    request("/datasets", {
      schema: S.CreatedDataset,
      method: "POST",
      form: uploadForm(accounts, transactions, name),
      ...o,
    }),
  activateDataset: (id: string, o: Sig = {}) =>
    request(`/datasets/${encodeURIComponent(id)}/activate`, { schema: S.Activation, method: "POST", ...o }),

  investigations: (q: { status?: S.CaseStatus | ""; page?: number; page_size?: number } = {}, o: Sig = {}) =>
    request("/investigations", { schema: S.InvestigationList, params: q as Params, ...o }),
  investigation: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}`, { schema: S.Investigation, ...o }),
  createInvestigation: (body: {
    title: string;
    description?: string;
    account_ids: string[];
    expected_data_source?: string;
    evidence?: { kind: "transaction" | "path"; transaction_ids: string[] }[];
  }, o: Sig = {}) =>
    request("/investigations", { schema: S.Investigation, method: "POST", json: body, ...o }),
  updateInvestigation: (id: string, body: { title?: string; description?: string; status?: S.CaseStatus }, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}`, { schema: S.Investigation, method: "PATCH", json: body, ...o }),
  deleteInvestigation: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}`, { schema: z.null(), method: "DELETE", ...o }),
  addCaseAccount: (id: string, accountId: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/accounts`, {
      schema: S.Investigation,
      method: "POST",
      json: { account_id: accountId },
      ...o,
    }),
  removeCaseAccount: (id: string, accountId: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/accounts/${encodeURIComponent(accountId)}`, {
      schema: S.Investigation,
      method: "DELETE",
      ...o,
    }),
  addNote: (id: string, body: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/notes`, { schema: S.Investigation, method: "POST", json: { body }, ...o }),
  addEvidence: (
    id: string,
    body: { kind: "transaction" | "path"; transaction_ids: string[]; note?: string },
    o: Sig = {},
  ) => request(`/investigations/${encodeURIComponent(id)}/evidence`, { schema: S.Investigation, method: "POST", json: body, ...o }),
  removeEvidence: (id: string, evidenceId: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/evidence/${encodeURIComponent(evidenceId)}`, {
      schema: S.Investigation,
      method: "DELETE",
      ...o,
    }),
  caseEvidence: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/evidence`, { schema: S.EvidenceList, ...o }),
  caseBrief: (id: string, o: Sig = {}) =>
    request(`/investigations/${encodeURIComponent(id)}/brief`, { schema: S.CaseBrief, ...o }),

  streamStatus: (o: Sig = {}) => request("/stream/status", { schema: S.StreamStatus, ...o }),
  streamStart: (body: { initial_ratio?: number; batch_size?: number }, o: Sig = {}) =>
    request("/stream/start", { schema: S.StreamStartResponse, method: "POST", json: body, ...o }),
  streamStep: (body: { batch_size?: number } = {}, o: Sig = {}) =>
    request("/stream/step", { schema: S.StreamStepResponse, method: "POST", json: body, ...o }),
  streamReset: (o: Sig = {}) =>
    request("/stream/reset", { schema: S.StreamResetResponse, method: "POST", ...o }),
};

function uploadForm(accounts: File, transactions: File, name?: string): FormData {
  const form = new FormData();
  form.append("accounts", accounts);
  form.append("transactions", transactions);
  if (name) form.append("name", name);
  return form;
}
