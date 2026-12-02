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
import { useI18n } from "@/lib/i18n/useLang";

type Step = "choose" | "validating" | "validated" | "saving" | "saved" | "activating" | "activated";

export function SummaryGrid({ s }: { s: ProcessingSummary }) {
  const { t } = useI18n();
  const values = [
    s.accounts_in,
    s.accounts_out,
    s.accounts_rejected,
    s.transactions_in,
    s.transactions_out,
    s.transactions_excluded,
    s.transactions_rejected,
    s.warnings,
  ];
  return (
    <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {t.upload.summaryLabels.map((k, idx) => (
        <div key={k} className="rounded-md border border-line bg-surface-2 px-3 py-2">
          <dt className="text-xs text-ink-2">{k}</dt>
          <dd className="tabular text-lg font-semibold">{formatInt(values[idx])}</dd>
        </div>
      ))}
    </dl>
  );
}

export function UploadPanel({ onChanged }: { onChanged: () => void }) {
  const { t } = useI18n();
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

  const issueColumns: Column<ValidationIssue>[] = [
    { key: "sev", header: t.upload.colSev, cell: (i) => <span className={i.severity === "error" ? "font-semibold text-high" : "text-medium"}>{i.severity === "error" ? t.upload.sevRejected : t.upload.sevWarning}</span> },
    { key: "table", header: t.upload.colFile, cell: (i) => i.table },
    { key: "row", header: t.upload.colRow, align: "right", cell: (i) => i.row_number ?? "—" },
    { key: "code", header: t.upload.colProblem, cell: (i) => <span className="font-mono text-xs">{i.code}</span> },
    { key: "field", header: t.upload.colField, cell: (i) => i.field ?? "—" },
    { key: "msg", header: t.upload.colDetail, className: "min-w-64", cell: (i) => i.message },
  ];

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
    <Card title={t.upload.title} description={t.upload.desc}>
      <div className="space-y-4">
        <details className="text-sm text-ink-2">
          <summary className="cursor-pointer font-medium text-ink">{t.upload.formatSummary}</summary>
          <div className="mt-2 space-y-2">
            <p><strong className="text-ink">accounts.csv</strong> {t.upload.accountsNeed} <code className="font-mono">account_id, account_type, account_status</code>. {t.upload.optional} <code className="font-mono">account_opened_at, account_category, country_code</code>.</p>
            <p><strong className="text-ink">transactions.csv</strong> {t.upload.accountsNeed} <code className="font-mono">transaction_id, timestamp, source_account_id, destination_account_id, amount, currency, transaction_type, transaction_status</code>. {t.upload.optional} <code className="font-mono">transaction_channel</code>.</p>
            <p>{t.upload.csvHint}</p>
          </div>
        </details>

        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t.upload.accountsFile}>
            {(id) => (
              <input id={id} ref={accountsRef} type="file" accept=".csv,text/csv" disabled={busy}
                onChange={(e) => { setAccounts(e.target.files?.[0] ?? null); reset(); }}
                className="block w-full text-sm file:mr-3 file:h-10 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-3 file:text-ink" />
            )}
          </Field>
          <Field label={t.upload.txFile}>
            {(id) => (
              <input id={id} ref={transactionsRef} type="file" accept=".csv,text/csv" disabled={busy}
                onChange={(e) => { setTransactions(e.target.files?.[0] ?? null); reset(); }}
                className="block w-full text-sm file:mr-3 file:h-10 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-3 file:text-ink" />
            )}
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="primary" onClick={validate} disabled={!accounts || !transactions || busy}><FileUp size={15} aria-hidden="true" /> {step === "validating" ? t.upload.checking : t.upload.checkFiles}</Button>
        </div>
        {step === "validating" && <LoadingBlock rows={2} label={t.upload.validating} />}
        {error && <ErrorState error={new Error(error)} />}

        {validation && (
          <div className="space-y-4 border-t border-line pt-4">
            <h3 className="text-base font-semibold">{t.upload.checkResult}</h3>
            <SummaryGrid s={validation.summary} />
            {!validation.usable ? (
              <Notice tone="warning" title={t.upload.unusableTitle}>{t.upload.unusableBody}</Notice>
            ) : rejected > 0 ? (
              <Notice tone="warning" title={t.upload.rejectedTitle(formatInt(rejected))}>{t.upload.rejectedBody}</Notice>
            ) : (
              <Notice title={t.upload.cleanTitle}>{t.upload.cleanBody}</Notice>
            )}
            {validation.issues_sample.length > 0 ? (
              <div>
                <p className="mb-2 text-sm text-ink-2">{t.upload.issuesSampleNote(validation.issues_sample.length)}</p>
                <div className="max-h-80 overflow-auto"><DataTable caption={t.upload.checkResult} columns={issueColumns} rows={validation.issues_sample} rowKey={(i) => `${i.table}-${i.row_number}-${i.code}-${i.field}`} /></div>
              </div>
            ) : (
              <EmptyState title={t.upload.noProblems} />
            )}

            {validation.usable && (
              <div className="space-y-3 border-t border-line pt-4">
                <Field label={t.upload.datasetNameLabel}>{(id) => <TextInput id={id} value={name} onChange={(e) => setName(e.target.value)} placeholder={accounts?.name.replace(/\.csv$/i, "")} disabled={step !== "validated"} />}</Field>
                <div className="flex flex-wrap items-center gap-2">
                  <Button onClick={save} disabled={step !== "validated"} variant={step === "validated" ? "primary" : "secondary"}>{step === "saving" ? t.upload.saving : t.upload.saveDataset}</Button>
                  <Button onClick={activate} disabled={step !== "saved"} variant={step === "saved" ? "primary" : "secondary"}><Play size={15} aria-hidden="true" /> {step === "activating" ? t.upload.activating : t.upload.useAndRun}</Button>
                </div>
                {saved && step !== "activated" && <p role="status" className="text-sm text-low">{t.upload.savedNotActive(saved.id)}</p>}
                {activation && (
                  <p role="status" className="flex items-start gap-2 text-sm text-low">
                    <CircleCheck size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
                    <span>{t.upload.activatedDone(saved?.name, formatInt(activation.accounts), formatInt(activation.transactions), formatInt(activation.high_risk_accounts))}</span>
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
