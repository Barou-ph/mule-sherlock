/**
 * Response contracts. Every API response is parsed with these schemas, so a
 * backend change that breaks the contract shows up as an explicit error
 * instead of undefined values in the UI. Keep in sync with docs/api-contract.md.
 */
import { z } from "zod";

export const RiskLevel = z.enum(["HIGH", "MEDIUM", "LOW"]);
export type RiskLevel = z.infer<typeof RiskLevel>;

const nullableString = z.string().nullable();

export const Health = z.object({
  status: z.string(),
  service: z.string(),
  accounts: z.number(),
  transactions: z.number(),
  data_source: z.string(),
  transaction_direction_known: z.boolean(),
});
export type Health = z.infer<typeof Health>;

export const Account = z.object({
  account_id: z.string(),
  account_type: z.string(),
  account_status: z.string(),
  account_category: nullableString,
  country_code: nullableString,
  account_opened_at: nullableString,
  risk_score: z.number(),
  risk_level: RiskLevel,
  category: z.string(),
  ml_score: z.number().nullable(),
  anomaly_percentile: z.number().nullable(),
  transaction_count: z.number(),
  counterparties: z.number(),
  total_inflow: z.number().nullable(),
  total_outflow: z.number().nullable(),
  flags: z.array(z.string()),
  data_source: z.string(),
});
export type Account = z.infer<typeof Account>;

export const AccountPage = z.object({
  items: z.array(Account),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
});
export type AccountPage = z.infer<typeof AccountPage>;

export const Summary = z.object({
  total_accounts: z.number(),
  total_transactions: z.number(),
  high_risk_accounts: z.number(),
  medium_risk_accounts: z.number(),
  low_risk_accounts: z.number(),
  total_transaction_amount: z.number(),
  risk_score_histogram: z.array(z.object({ lower: z.number(), upper: z.number(), count: z.number() })),
  flag_counts: z.record(z.string(), z.number()),
  data_source: z.string(),
  transaction_direction_known: z.boolean(),
  notice: z.string(),
});
export type Summary = z.infer<typeof Summary>;

export const Timeseries = z.object({
  points: z.array(
    z.object({
      period: z.string(),
      transaction_count: z.number(),
      total_amount: z.number(),
      high_risk_transaction_count: z.number(),
    }),
  ),
});
export type Timeseries = z.infer<typeof Timeseries>;

export const Transaction = z.object({
  transaction_id: z.string(),
  timestamp: z.string(),
  source_account_id: z.string(),
  destination_account_id: z.string(),
  amount: z.number(),
  currency: z.string(),
  transaction_type: z.string(),
  transaction_channel: nullableString,
  transaction_status: z.string(),
});
export type Transaction = z.infer<typeof Transaction>;

export const TransactionPage = z.object({
  items: z.array(Transaction),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
  total_amount: z.number(),
});
export type TransactionPage = z.infer<typeof TransactionPage>;

export const NetworkNode = z.object({
  id: z.string(),
  label: z.string(),
  risk_score: z.number(),
  risk_level: RiskLevel,
  account_type: z.string(),
  account_status: z.string(),
  transaction_count: z.number(),
  flags: z.array(z.string()),
  is_focus: z.boolean(),
  is_seed: z.boolean(),
});
export type NetworkNode = z.infer<typeof NetworkNode>;

export const NetworkEdge = z.object({
  id: z.string(),
  source: z.string(),
  target: z.string(),
  amount: z.number(),
  transaction_count: z.number(),
  first_timestamp: z.string(),
  last_timestamp: z.string(),
});
export type NetworkEdge = z.infer<typeof NetworkEdge>;

export const Network = z.object({
  account_id: z.string().optional(),
  directed: z.boolean(),
  nodes: z.array(NetworkNode),
  edges: z.array(NetworkEdge),
  truncated: z.boolean(),
  total_candidates: z.number(),
  filtered_transaction_count: z.number().optional(),
  note: nullableString,
});
export type Network = z.infer<typeof Network>;

export const PathHop = z.object({
  transaction_id: z.string(),
  source_account_id: z.string(),
  destination_account_id: z.string(),
  amount: z.number(),
  timestamp: z.string(),
});
export type PathHop = z.infer<typeof PathHop>;

export const CandidatePath = z.object({
  hops: z.array(PathHop),
  hop_count: z.number(),
  start: z.string(),
  end: z.string(),
  duration_seconds: z.number(),
  first_amount: z.number(),
  last_amount: z.number(),
  bottleneck_amount: z.number(),
});
export type CandidatePath = z.infer<typeof CandidatePath>;

export const PathsResult = z.object({
  source_account_id: z.string(),
  target_account_id: z.string(),
  parameters: z.object({
    window_hours: z.number(),
    max_hops: z.number(),
    min_amount: z.number().nullable(),
    max_paths: z.number(),
  }),
  path_count: z.number(),
  paths: z.array(CandidatePath),
  truncated: z.boolean(),
  expansions: z.number(),
  notice: z.string(),
});
export type PathsResult = z.infer<typeof PathsResult>;

export const Finding = z.object({ code: z.string(), description: z.string(), severity: z.string() });
export const AccountReport = z.object({
  account_id: z.string(),
  title: z.string(),
  risk_score: z.number(),
  risk_level: RiskLevel,
  executive_summary: z.string(),
  findings: z.array(Finding),
  limitations: z.array(z.string()),
  recommended_actions: z.array(z.string()),
  generated_at: z.string(),
});
export type AccountReport = z.infer<typeof AccountReport>;

export const ChatQueryResult = z.object({
  data_source: z.string(),
  account_ids: z.array(z.string()),
  transactions: z.array(z.object({
    transaction_id: z.string(),
    timestamp: z.string().nullable(),
    source_account_id: z.string(),
    destination_account_id: z.string(),
    amount: z.number(),
    currency: z.string(),
  })),
  paths: z.array(z.array(z.string())),
});

export const AIInvestigation = z.object({
  query_result: ChatQueryResult.optional(),
  ranking_model_version: z.string().nullish(),
  interpretation: z.string().optional(),
  account_id: z.string(),
  question: z.string().optional(),
  answer: z.string(),
  risk_score: z.number(),
  risk_level: RiskLevel,
  key_findings: z.array(z.object({
    title: z.string(),
    explanation: z.string(),
    evidence_transaction_ids: z.array(z.string()),
    confidence_label: z.string(),
  })),
  recommended_actions: z.array(z.string()),
  limitations: z.array(z.string()),
  evidence_transaction_ids: z.array(z.string()),
  model: z.string(),
  ai_generated: z.boolean(),
});
export type AIInvestigation = z.infer<typeof AIInvestigation>;

export const AIStatus = z.object({ configured: z.boolean(), provider: z.string().nullable(), model: z.string().nullable() });
export const AIReport = z.object({ account_id: z.string(), rule_based_report: AccountReport, ai_analysis: AIInvestigation });

// ---- rule evidence, model scores and reports ------------------------------------
export const RuleEvidence = z.object({
  code: z.string(),
  title: z.string(),
  points: z.number(),
  description: z.string(),
  metrics: z.record(z.string(), z.unknown()),
  transaction_ids: z.array(z.string()),
  transaction_count: z.number(),
  evidence_truncated: z.boolean(),
  related_accounts: z.array(z.string()),
  adjustment: z.string(),
});
export type RuleEvidence = z.infer<typeof RuleEvidence>;

export const ModelFactor = z.object({
  feature: z.string(),
  value: z.number(),
  typical_value: z.number(),
  z_score: z.number(),
  importance: z.number(),
  contribution: z.number(),
  direction: z.string(),
});

export const MlBlock = z.union([
  z.object({ available: z.literal(false), reason: z.string(), notice: z.string() }),
  z.object({
    available: z.literal(true),
    model_version: z.string().nullable(),
    ml_score: z.number(),
    rank: z.number(),
    ranked_accounts: z.number(),
    anomaly_score: z.number(),
    anomaly_percentile: z.number(),
    top_factors: z.array(ModelFactor),
    factors_note: z.string(),
    notice: z.string(),
  }),
]);
export type MlBlock = z.infer<typeof MlBlock>;

export const SupportingTransaction = z.object({
  transaction_id: z.string(),
  timestamp: nullableString,
  source_account_id: z.string(),
  destination_account_id: z.string(),
  amount: z.number(),
  currency: z.string(),
});

export const AccountRisk = z.object({
  account_id: z.string(),
  risk_score: z.number(),
  risk_level: RiskLevel,
  category: z.string(),
  category_label: z.string(),
  rules: z.array(RuleEvidence),
  adjustments: z.array(z.object({ code: z.string(), points: z.number(), description: z.string() })),
  supporting_transactions: z.array(SupportingTransaction),
  supporting_transactions_total: z.number(),
  network_connections: z.array(
    z.object({ account_id: z.string(), transaction_count: z.number(), total_amount: z.number(), directions: z.array(z.string()), flagged: z.boolean() }),
  ),
  explanation: z.string(),
  ml: MlBlock,
  detectors_skipped: z.record(z.string(), z.string()),
  notice: z.string(),
});
export type AccountRisk = z.infer<typeof AccountRisk>;

export const ReportCreated = z.object({
  report_id: z.string(),
  created_at: z.string(),
  account_id: z.string(),
  human_review_required: z.boolean(),
  narrative: z.object({ source: z.string(), llm: z.object({ used: z.boolean(), reason: z.string().nullable().optional() }).passthrough() }).passthrough(),
  evidence: z.array(z.object({ evidence_id: z.string() }).passthrough()),
});
export type ReportCreated = z.infer<typeof ReportCreated>;

// ---- datasets and data quality ------------------------------------------------
export const ProcessingSummary = z.object({
  accounts_in: z.number(),
  accounts_out: z.number(),
  accounts_rejected: z.number(),
  transactions_in: z.number(),
  transactions_out: z.number(),
  transactions_excluded: z.number(),
  transactions_rejected: z.number(),
  errors: z.number(),
  warnings: z.number(),
});
export type ProcessingSummary = z.infer<typeof ProcessingSummary>;

export const DatasetInfo = z.object({
  id: z.string(),
  name: z.string(),
  kind: z.string(),
  active: z.boolean(),
  created_at: nullableString,
  summary: ProcessingSummary.nullable(),
});
export type DatasetInfo = z.infer<typeof DatasetInfo>;

export const DatasetList = z.object({ items: z.array(DatasetInfo), active: z.string().nullable() });
export type DatasetList = z.infer<typeof DatasetList>;

const Distribution = z.object({
  count: z.number(),
  min: z.number(),
  max: z.number(),
  mean: z.number(),
  std: z.number(),
  quantiles: z.record(z.string(), z.number()),
});

export const QualityReport = z.object({
  totals: z.object({
    accounts_raw_rows: z.number(),
    accounts_valid: z.number(),
    accounts_rejected: z.number(),
    transactions_raw_rows: z.number(),
    transactions_valid_included: z.number(),
    transactions_excluded_by_status: z.number(),
    transactions_rejected: z.number(),
  }),
  missing_values: z.object({
    accounts: z.record(z.string(), z.number()),
    transactions: z.record(z.string(), z.number()),
  }),
  issue_counts: z.object({
    accounts: z.record(z.string(), z.number()),
    transactions: z.record(z.string(), z.number()),
  }),
  duplicate_records: z.object({
    accounts: z.number(),
    transactions_exact: z.number(),
    transactions_id_conflict: z.number(),
  }),
  amount_distribution: Distribution.extend({
    log10_histogram: z.array(z.object({ lower: z.number(), upper: z.number(), count: z.number() })),
  }),
  transaction_frequency: z.object({
    per_account_histogram: z.array(z.object({ bucket: z.string(), accounts: z.number() })),
  }),
  unique_accounts: z.object({
    source: z.number(),
    destination: z.number(),
    accounts_without_transactions: z.number(),
  }),
  time_coverage: z.object({
    first_transaction: nullableString,
    last_transaction: nullableString,
    span_days: z.number().nullable(),
    distinct_days_with_activity: z.number(),
  }),
  categorical_distributions: z.record(z.string(), z.record(z.string(), z.number())),
});
export type QualityReport = z.infer<typeof QualityReport>;

export const ActiveQuality = QualityReport.extend({
  dataset: z.object({
    id: z.string(),
    name: z.string(),
    kind: z.string(),
    direction_known: z.boolean(),
    adapter_assumptions: z.array(z.string()),
  }),
});
export type ActiveQuality = z.infer<typeof ActiveQuality>;

export const ValidationIssue = z.object({
  table: z.string(),
  code: z.string(),
  severity: z.string(),
  row_number: z.number().nullable(),
  record_id: nullableString,
  field: nullableString,
  message: z.string(),
});
export type ValidationIssue = z.infer<typeof ValidationIssue>;

export const ValidationResult = z.object({
  summary: ProcessingSummary,
  quality: QualityReport,
  issues_sample: z.array(ValidationIssue),
  usable: z.boolean(),
});
export type ValidationResult = z.infer<typeof ValidationResult>;

export const CreatedDataset = z.object({ dataset: DatasetInfo, summary: ProcessingSummary });
export type CreatedDataset = z.infer<typeof CreatedDataset>;

export const Activation = z.object({
  dataset_id: z.string(),
  data_source: z.string(),
  accounts: z.number(),
  transactions: z.number(),
  transaction_direction_known: z.boolean(),
  high_risk_accounts: z.number(),
  medium_risk_accounts: z.number(),
});
export type Activation = z.infer<typeof Activation>;

// ---- investigations -------------------------------------------------------------
export const CaseStatus = z.enum(["open", "in_review", "closed"]);
export type CaseStatus = z.infer<typeof CaseStatus>;

export const Note = z.object({ id: z.number(), body: z.string(), created_at: z.string() });
export const EvidenceItem = z.object({
  evidence_id: z.string(),
  kind: z.enum(["transaction", "path"]),
  transaction_ids: z.array(z.string()),
  note: nullableString,
  added_at: z.string(),
});
export type EvidenceItem = z.infer<typeof EvidenceItem>;

export const Investigation = z.object({
  id: z.string(),
  title: z.string(),
  description: z.string(),
  status: CaseStatus,
  data_source: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  account_ids: z.array(z.string()),
  notes: z.array(Note),
  evidence: z.array(EvidenceItem),
});
export type Investigation = z.infer<typeof Investigation>;

export const InvestigationList = z.object({
  items: z.array(Investigation),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
});
export type InvestigationList = z.infer<typeof InvestigationList>;

export const ResolvedEvidence = EvidenceItem.extend({
  transactions: z.array(Transaction),
  missing_transaction_ids: z.array(z.string()),
});
export type ResolvedEvidence = z.infer<typeof ResolvedEvidence>;

export const EvidenceList = z.object({ investigation_id: z.string(), items: z.array(ResolvedEvidence) });

export const CaseBrief = z.object({
  investigation: Investigation.omit({ account_ids: true, notes: true, evidence: true }),
  generated_at: z.string(),
  current_data_source: z.string(),
  dataset_matches_case: z.boolean(),
  accounts: z.array(z.object({ account_id: z.string(), account: Account, report: AccountReport })),
  evidence: z.array(ResolvedEvidence),
  notes: z.array(Note),
  limitations: z.array(z.string()),
  human_review_required: z.boolean(),
});
export type CaseBrief = z.infer<typeof CaseBrief>;

// ---- live transaction stream replay -------------------------------------------
export const StreamStatus = z.object({
  active: z.boolean(),
  dataset_id: nullableString,
  data_source: nullableString,
  initial_count: z.number(),
  streamed_count: z.number(),
  remaining_count: z.number(),
  current_count: z.number(),
  total_count: z.number(),
  progress_pct: z.number(),
  initial_ratio: z.number(),
  batch_size: z.number(),
  latest_timestamp: nullableString,
  started_at: nullableString,
  last_step_ms: z.number().nullable(),
  completed: z.boolean(),
});
export type StreamStatus = z.infer<typeof StreamStatus>;

export const StreamStartResponse = z.object({
  status: StreamStatus,
  elapsed_ms: z.number(),
  high_risk_accounts: z.number(),
  medium_risk_accounts: z.number(),
});
export type StreamStartResponse = z.infer<typeof StreamStartResponse>;

export const StreamTxItem = z.object({
  transaction_id: z.string(),
  timestamp: nullableString,
  source_account_id: z.string(),
  destination_account_id: z.string(),
  amount: z.number(),
  currency: z.string(),
  transaction_type: z.string(),
  involves_high_risk: z.boolean(),
});
export type StreamTxItem = z.infer<typeof StreamTxItem>;

export const StreamScoreChange = z.object({
  account_id: z.string(),
  before_score: z.number(),
  after_score: z.number(),
  delta: z.number(),
  before_level: RiskLevel,
  after_level: RiskLevel,
  escalated: z.boolean(),
  new_flags: z.array(z.string()),
});
export type StreamScoreChange = z.infer<typeof StreamScoreChange>;

export const StreamStepResponse = z.object({
  status: StreamStatus,
  ingested_count: z.number(),
  elapsed_ms: z.number(),
  transactions_sample: z.array(StreamTxItem),
  score_changes: z.array(StreamScoreChange),
  escalated_count: z.number(),
  high_risk_accounts: z.number(),
  total_transactions: z.number(),
});
export type StreamStepResponse = z.infer<typeof StreamStepResponse>;

export const StreamResetResponse = z.object({
  status: StreamStatus,
  high_risk_accounts: z.number(),
  total_transactions: z.number(),
});
export type StreamResetResponse = z.infer<typeof StreamResetResponse>;
