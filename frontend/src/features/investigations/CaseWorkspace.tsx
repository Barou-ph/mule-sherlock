"use client";

import { Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Field, Select, TextArea, TextInput } from "@/components/ui/Form";
import { RiskBadge, RiskScore } from "@/components/ui/Risk";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import { DataTable, type Column } from "@/components/ui/Table";
import { AccountLink } from "@/features/accounts/AccountLink";
import { CaseReport } from "@/features/investigations/CaseReport";
import { ApiError, errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { CaseBrief, CaseStatus, ResolvedEvidence } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatDateTime } from "@/lib/format";
import { CASE_STATUS_LABELS, flagLabel } from "@/lib/labels";

type Account = CaseBrief["accounts"][number];

/** Run a mutation, then refresh. Errors are shown next to the action that failed. */
function useAction(reload: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function run(fn: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      await fn();
      reload();
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function EvidenceCard({ ev, onRemove, busy }: { ev: ResolvedEvidence; onRemove: () => void; busy: boolean }) {
  const isPath = ev.kind === "path";
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">{ev.evidence_id}</p>
          <p className="text-xs text-ink-3">Added {formatDateTime(ev.added_at)}</p>
        </div>
        <Button size="sm" variant="ghost" onClick={onRemove} disabled={busy} aria-label={`Remove evidence ${ev.evidence_id}`}><Trash2 size={14} aria-hidden="true" /> Remove</Button>
      </div>
      {ev.note && <p className="mt-1 text-sm text-ink-2">{ev.note}</p>}
      {ev.missing_transaction_ids.length > 0 && <p className="mt-1 text-sm text-medium">Not found in the active dataset: {ev.missing_transaction_ids.join(", ")}</p>}
      <ol className="mt-2 space-y-1 text-sm">
        {ev.transactions.map((t, i) => (
          <li key={t.transaction_id} className="flex flex-wrap items-center gap-x-2">
            {isPath && <span className="text-ink-3">{i + 1}.</span>}
            <AccountLink id={t.source_account_id} /> <span aria-hidden="true">→</span> <AccountLink id={t.destination_account_id} />
            <span className="tabular font-medium">{formatAmount(t.amount)} {t.currency}</span>
            <span className="text-ink-2">{formatDateTime(t.timestamp)}</span>
            <span className="font-mono text-xs text-ink-3">{t.transaction_id}</span>
          </li>
        ))}
      </ol>
      {isPath && <p className="mt-2 text-xs text-ink-3">A candidate path is a time-ordered chain of real transfers. It does not show that the same funds moved along it.</p>}
    </li>
  );
}

export function CaseWorkspace({ caseId }: { caseId: string }) {
  const router = useRouter();
  const { data, error, reload } = useApi(`brief:${caseId}`, (signal) => api.caseBrief(caseId, { signal }));
  const [showReport, setShowReport] = useState(false);
  const [accountId, setAccountId] = useState("");
  const [txId, setTxId] = useState("");
  const [txNote, setTxNote] = useState("");
  const [note, setNote] = useState("");
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const accountsAction = useAction(reload);
  const evidenceAction = useAction(reload);
  const notesAction = useAction(reload);
  const caseAction = useAction(reload);

  if (error != null) {
    const missing = error instanceof ApiError && error.status === 404;
    return (
      <>
        <PageHeader title={missing ? "Case not found" : "Case"} back={<Link href="/investigations" className="text-accent hover:underline">All cases</Link>} />
        {missing ? <EmptyState title={`No case ${caseId}`}>It may have been deleted.</EmptyState> : <ErrorState error={error} onRetry={reload} />}
      </>
    );
  }
  if (!data) return <LoadingBlock rows={8} label="Loading case" />;

  const c = data.investigation;
  const columns: Column<Account>[] = [
    { key: "id", header: "Account", cell: (a) => <AccountLink id={a.account_id} /> },
    { key: "risk", header: "Risk level", cell: (a) => <RiskBadge level={a.account.risk_level} /> },
    { key: "score", header: "Score", cell: (a) => <RiskScore score={a.account.risk_score} level={a.account.risk_level} /> },
    { key: "flags", header: "Triggered patterns", className: "min-w-56", cell: (a) => <span className="text-sm text-ink-2">{a.account.flags.filter((f) => f !== "NO_STRONG_RULE_SIGNAL").map(flagLabel).join(", ") || "None"}</span> },
    { key: "rm", header: "", cell: (a) => <Button size="sm" variant="ghost" disabled={accountsAction.busy} onClick={() => accountsAction.run(() => api.removeCaseAccount(caseId, a.account_id))} aria-label={`Remove account ${a.account_id} from case`}><Trash2 size={14} aria-hidden="true" /> Remove</Button> },
  ];

  const txEvidence = data.evidence.filter((e) => e.kind === "transaction");
  const pathEvidence = data.evidence.filter((e) => e.kind === "path");

  return (
    <>
      <div className="no-print">
        <PageHeader
          back={<Link href="/investigations" className="text-accent hover:underline">All cases</Link>}
          title={c.title}
          subtitle={<><span className="font-mono text-sm">{c.id}</span> · opened {formatDateTime(c.created_at)} · data source <span className="font-mono text-sm">{c.data_source}</span></>}
          actions={<Button variant="primary" onClick={() => setShowReport((v) => !v)}>{showReport ? "Hide report" : "Generate report"}</Button>}
        />
      </div>

      <div className="space-y-6">
        {!data.dataset_matches_case && (
          <Notice tone="warning" title="Different dataset is active" className="no-print">
            This case was opened on {c.data_source}, but {data.current_data_source} is active now. Account figures come from the active dataset, and evidence missing from it is flagged.
          </Notice>
        )}

        {showReport && <CaseReport brief={data} />}

        <div className="no-print space-y-6">
          <Card
            title="Case details"
            action={!editing ? <Button size="sm" onClick={() => { setTitle(c.title); setDescription(c.description); setEditing(true); }}>Edit</Button> : undefined}
          >
            {editing ? (
              <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); if (await caseAction.run(() => api.updateInvestigation(caseId, { title: title.trim(), description: description.trim() }))) setEditing(false); }}>
                <Field label="Title">{(id) => <TextInput id={id} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />}</Field>
                <Field label="Description">{(id) => <TextArea id={id} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />}</Field>
                <div className="flex gap-2"><Button type="submit" variant="primary" disabled={caseAction.busy}>Save</Button><Button onClick={() => setEditing(false)}>Cancel</Button></div>
              </form>
            ) : (
              <div className="space-y-3">
                <p className="text-ink-2">{c.description || "No description."}</p>
                <div className="max-w-xs">
                  <Field label="Review status" hint="Tracks your workflow. It is not a finding about any account.">
                    {(id) => (
                      <Select id={id} value={c.status} disabled={caseAction.busy} onChange={(e) => caseAction.run(() => api.updateInvestigation(caseId, { status: e.target.value as CaseStatus }))}>
                        {(Object.keys(CASE_STATUS_LABELS) as CaseStatus[]).map((s) => <option key={s} value={s}>{CASE_STATUS_LABELS[s]}</option>)}
                      </Select>
                    )}
                  </Field>
                </div>
              </div>
            )}
            {caseAction.error && <p role="alert" className="mt-2 text-sm text-high">{caseAction.error}</p>}
          </Card>

          <Card title="Accounts under review" description="Accounts selected for this case.">
            {data.accounts.length === 0 ? (
              <EmptyState title="No accounts yet">Add accounts from the Suspicious accounts list, an account page or the network explorer, or type an id below.</EmptyState>
            ) : (
              <DataTable caption="Accounts in this case" columns={columns} rows={data.accounts} rowKey={(a) => a.account_id} />
            )}
            <form className="mt-4 flex flex-wrap items-end gap-2" onSubmit={async (e) => { e.preventDefault(); if (accountId.trim() && (await accountsAction.run(() => api.addCaseAccount(caseId, accountId.trim())))) setAccountId(""); }}>
              <div className="w-64"><Field label="Add account by id">{(id) => <TextInput id={id} value={accountId} onChange={(e) => setAccountId(e.target.value)} placeholder="ACC000123" />}</Field></div>
              <Button type="submit" disabled={!accountId.trim() || accountsAction.busy}>Add account</Button>
            </form>
            {accountsAction.error && <p role="alert" className="mt-2 text-sm text-high">{accountsAction.error}</p>}
          </Card>

          <Card title="Evidence" description="Transactions and candidate paths you collected. Each item points to real records in the dataset.">
            <h3 className="mb-2 text-base font-semibold">Transactions</h3>
            {txEvidence.length === 0 ? <p className="text-sm text-ink-2">None yet. Add transactions from an account page or from a link in the network explorer.</p> : (
              <ul className="space-y-3">{txEvidence.map((ev) => <EvidenceCard key={ev.evidence_id} ev={ev} busy={evidenceAction.busy} onRemove={() => evidenceAction.run(() => api.removeEvidence(caseId, ev.evidence_id))} />)}</ul>
            )}
            <h3 className="mb-2 mt-5 text-base font-semibold">Candidate paths</h3>
            {pathEvidence.length === 0 ? <p className="text-sm text-ink-2">None yet. Find paths between two accounts in the network explorer.</p> : (
              <ul className="space-y-3">{pathEvidence.map((ev) => <EvidenceCard key={ev.evidence_id} ev={ev} busy={evidenceAction.busy} onRemove={() => evidenceAction.run(() => api.removeEvidence(caseId, ev.evidence_id))} />)}</ul>
            )}
            <form className="mt-5 grid gap-2 border-t border-line pt-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={async (e) => { e.preventDefault(); if (txId.trim() && (await evidenceAction.run(() => api.addEvidence(caseId, { kind: "transaction", transaction_ids: [txId.trim()], note: txNote.trim() || undefined })))) { setTxId(""); setTxNote(""); } }}>
              <Field label="Add a transaction by id">{(id) => <TextInput id={id} value={txId} onChange={(e) => setTxId(e.target.value)} placeholder="TX000000123" />}</Field>
              <Field label="Why it matters (optional)">{(id) => <TextInput id={id} value={txNote} onChange={(e) => setTxNote(e.target.value)} maxLength={1000} />}</Field>
              <Button type="submit" disabled={!txId.trim() || evidenceAction.busy}>Add evidence</Button>
            </form>
            {evidenceAction.error && <p role="alert" className="mt-2 text-sm text-high">{evidenceAction.error}</p>}
          </Card>

          <Card title="Analyst notes">
            <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); if (note.trim() && (await notesAction.run(() => api.addNote(caseId, note.trim())))) setNote(""); }}>
              <Field label="Add a note">{(id) => <TextArea id={id} value={note} onChange={(e) => setNote(e.target.value)} maxLength={5000} placeholder="What did you check, and what did you conclude or still need to check?" />}</Field>
              <Button type="submit" variant="primary" disabled={!note.trim() || notesAction.busy}>Save note</Button>
            </form>
            {notesAction.error && <p role="alert" className="mt-2 text-sm text-high">{notesAction.error}</p>}
            {data.notes.length === 0 ? <p className="mt-4 text-sm text-ink-2">No notes yet.</p> : (
              <ul className="mt-4 space-y-3">
                {[...data.notes].reverse().map((n) => (
                  <li key={n.id} className="rounded-lg border border-line p-3">
                    <p className="text-xs text-ink-3">{formatDateTime(n.created_at)}</p>
                    <p className="mt-1 whitespace-pre-wrap">{n.body}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Delete case" description="Removes the case with its notes and evidence list. Accounts and transactions are not affected.">
            {confirmDelete ? (
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm">Delete {c.id} permanently?</p>
                <Button variant="danger" disabled={caseAction.busy} onClick={async () => { if (await caseAction.run(() => api.deleteInvestigation(caseId))) router.push("/investigations"); }}>Yes, delete</Button>
                <Button onClick={() => setConfirmDelete(false)}>Keep it</Button>
              </div>
            ) : (
              <Button variant="danger" onClick={() => setConfirmDelete(true)}><Trash2 size={14} aria-hidden="true" /> Delete this case</Button>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
