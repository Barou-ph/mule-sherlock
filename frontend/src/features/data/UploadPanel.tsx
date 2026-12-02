"use client";

import { CircleCheck, FileUp, Play } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field, TextInput } from "@/components/ui/Form";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import { DataTable, type Column } from "@/components/ui/Table";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { Activation, DatasetInfo, ProcessingSummary, ValidationIssue, ValidationResult } from "@/lib/api/schemas";
import { formatInt } from "@/lib/format";

type Step = "choose" | "validating" | "validated" | "saving" | "saved" | "activating" | "activated";

const ISSUE_COLUMNS: Column<ValidationIssue>[] = [
  { key: "sev", header: "Severity", cell: (i) => <span className={i.severity === "error" ? "font-semibold text-high" : "text-medium"}>{i.severity === "error" ? "Rejected" : "Warning"}</span> },
  { key: "table", header: "File", cell: (i) => i.table },
  { key: "row", header: "Row", align: "right", cell: (i) => i.row_number ?? "—" },
  { key: "code", header: "Problem", cell: (i) => <span className="font-mono text-xs">{i.code}</span> },
  { key: "field", header: "Field", cell: (i) => i.field ?? "—" },
  { key: "msg", header: "Detail", className: "min-w-64", cell: (i) => i.message },
];

export function SummaryGrid({ s }: { s: ProcessingSummary }) {
  const items: Array<[string, number]> = [
    ["Accounts read", s.accounts_in],
    ["Accounts accepted", s.accounts_out],
    ["Accounts rejected", s.accounts_rejected],
    ["Transactions read", s.transactions_in],
    ["Transactions accepted", s.transactions_out],
    ["Set aside (not completed)", s.transactions_excluded],
    ["Transactions rejected", s.transactions_rejected],
    ["Warnings", s.warnings],
  ];
  return (
    <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {items.map(([k, v]) => (
        <div key={k} className="rounded-md border border-line bg-surface-2 px-3 py-2">
          <dt className="text-xs text-ink-2">{k}</dt>
          <dd className="tabular text-lg font-semibold">{formatInt(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

export function UploadPanel({ onChanged }: { onChanged: () => void }) {
  const accountsRef = useRef<HTMLInputElement>(null);
  const transactionsRef = useRef<HTMLInputElement>(null);
  const [accounts, setAccounts] = useState<File | null>(null);
  const [transactions, setTransactions] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [step, setStep] = useState<Step>("choose");
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [saved, setSaved] = useState<DatasetInfo | null>(null);
  const [activation, setActivation] = useState<Activation | null>(null);
  const [error, setError] = useState<string | null>(null);

  function reset() {
    setStep("choose");
    setValidation(null);
    setSaved(null);
    setActivation(null);
    setError(null);
  }

  async function validate() {
    if (!accounts || !transactions) return;
    setStep("validating");
    setError(null);
    try {
      setValidation(await api.validateUpload(accounts, transactions));
      setStep("validated");
    } catch (e) {
      setError(errorMessage(e));
      setStep("choose");
    }
  }

  async function save() {
    if (!accounts || !transactions) return;
    setStep("saving");
    setError(null);
    try {
      const created = await api.createDataset(name.trim() || accounts.name.replace(/\.csv$/i, ""), accounts, transactions);
      setSaved(created.dataset);
      setStep("saved");
      onChanged();
    } catch (e) {
      setError(errorMessage(e));
      setStep("validated");
    }
  }

  async function activate() {
    if (!saved) return;
    setStep("activating");
    setError(null);
    try {
      setActivation(await api.activateDataset(saved.id));
      setStep("activated");
      onChanged();
    } catch (e) {
      setError(errorMessage(e));
      setStep("saved");
    }
  }

  const busy = step === "validating" || step === "saving" || step === "activating";
  const rejected = validation ? validation.summary.accounts_rejected + validation.summary.transactions_rejected : 0;

  return (
    <Card title="Upload your own data" description="Use synthetic or properly anonymized records only. Do not upload real customer data or bank credentials.">
      <div className="space-y-4">
        <details className="text-sm text-ink-2">
          <summary className="cursor-pointer font-medium text-ink">Required file format</summary>
          <div className="mt-2 space-y-2">
            <p><strong className="text-ink">accounts.csv</strong> needs <code className="font-mono">account_id, account_type, account_status</code>. Optional: <code className="font-mono">account_opened_at, account_category, country_code</code>.</p>
            <p><strong className="text-ink">transactions.csv</strong> needs <code className="font-mono">transaction_id, timestamp, source_account_id, destination_account_id, amount, currency, transaction_type, transaction_status</code>. Optional: <code className="font-mono">transaction_channel</code>.</p>
            <p>UTF-8 CSV with a header row, up to 25 MB per file. Only COMPLETED transactions are analysed. See the data dictionary in the docs for allowed values.</p>
          </div>
        </details>

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Accounts file (CSV)">
            {(id) => (
              <input id={id} ref={accountsRef} type="file" accept=".csv,text/csv" disabled={busy}
                onChange={(e) => { setAccounts(e.target.files?.[0] ?? null); reset(); }}
                className="block w-full text-sm file:mr-3 file:h-10 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-3 file:text-ink" />
            )}
          </Field>
          <Field label="Transactions file (CSV)">
            {(id) => (
              <input id={id} ref={transactionsRef} type="file" accept=".csv,text/csv" disabled={busy}
                onChange={(e) => { setTransactions(e.target.files?.[0] ?? null); reset(); }}
                className="block w-full text-sm file:mr-3 file:h-10 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-3 file:text-ink" />
            )}
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="primary" onClick={validate} disabled={!accounts || !transactions || busy}><FileUp size={15} aria-hidden="true" /> {step === "validating" ? "Checking…" : "Check files"}</Button>
        </div>
        {step === "validating" && <LoadingBlock rows={2} label="Validating files" />}
        {error && <ErrorState error={new Error(error)} />}

        {validation && (
          <div className="space-y-4 border-t border-line pt-4">
            <h3 className="text-base font-semibold">Check result</h3>
            <SummaryGrid s={validation.summary} />
            {!validation.usable ? (
              <Notice tone="warning" title="These files cannot be used">No valid accounts or transactions remain after validation. Fix the problems below and check again.</Notice>
            ) : rejected > 0 ? (
              <Notice tone="warning" title={`${formatInt(rejected)} record${rejected === 1 ? "" : "s"} will be rejected`}>Rejected rows are listed below with the reason. They are left out of the analysis, and the rest of the data is used.</Notice>
            ) : (
              <Notice title="No rejected records">Every row passed validation.</Notice>
            )}
            {validation.issues_sample.length > 0 ? (
              <div>
                <p className="mb-2 text-sm text-ink-2">Showing up to {validation.issues_sample.length} problems (rows are numbered as in the file, header = row 1).</p>
                <div className="max-h-80 overflow-auto"><DataTable caption="Validation problems" columns={ISSUE_COLUMNS} rows={validation.issues_sample} rowKey={(i) => `${i.table}-${i.row_number}-${i.code}-${i.field}`} /></div>
              </div>
            ) : (
              <EmptyState title="No problems found" />
            )}

            {validation.usable && (
              <div className="space-y-3 border-t border-line pt-4">
                <Field label="Name for this dataset">{(id) => <TextInput id={id} value={name} onChange={(e) => setName(e.target.value)} placeholder={accounts?.name.replace(/\.csv$/i, "")} disabled={step !== "validated"} />}</Field>
                <div className="flex flex-wrap items-center gap-2">
                  <Button onClick={save} disabled={step !== "validated"} variant={step === "validated" ? "primary" : "secondary"}>{step === "saving" ? "Saving…" : "Save dataset"}</Button>
                  <Button onClick={activate} disabled={step !== "saved"} variant={step === "saved" ? "primary" : "secondary"}><Play size={15} aria-hidden="true" /> {step === "activating" ? "Running analysis…" : "Use it and run analysis"}</Button>
                </div>
                {saved && step !== "activated" && <p role="status" className="text-sm text-low">Saved as {saved.id}. It is not active yet.</p>}
                {activation && (
                  <p role="status" className="flex items-start gap-2 text-sm text-low">
                    <CircleCheck size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
                    <span>Analysis finished for {saved?.name}: {formatInt(activation.accounts)} accounts and {formatInt(activation.transactions)} transactions scored. {formatInt(activation.high_risk_accounts)} accounts are high review priority. Every page now shows this dataset.</span>
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
