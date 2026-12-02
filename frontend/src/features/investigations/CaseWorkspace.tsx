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
import { useI18n } from "@/lib/i18n/useLang";
import { CASE_STATUS_LABELS, caseStatusLabel, flagLabel } from "@/lib/labels";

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
  const { t } = useI18n();
  const isPath = ev.kind === "path";
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">{ev.evidence_id}</p>
          <p className="text-xs text-ink-3">{t.caseWorkspace.addedAt} {formatDateTime(ev.added_at)}</p>
        </div>
        <Button size="sm" variant="ghost" onClick={onRemove} disabled={busy} aria-label={`${t.common.remove} ${ev.evidence_id}`}><Trash2 size={14} aria-hidden="true" /> {t.common.remove}</Button>
      </div>
      {ev.note && <p className="mt-1 text-sm text-ink-2">{ev.note}</p>}
      {ev.missing_transaction_ids.length > 0 && <p className="mt-1 text-sm text-medium">{t.caseWorkspace.missingTx(ev.missing_transaction_ids.join(", "))}</p>}
      <ol className="mt-2 space-y-1 text-sm">
        {ev.transactions.map((tx, i) => (
          <li key={tx.transaction_id} className="flex flex-wrap items-center gap-x-2">
            {isPath && <span className="text-ink-3">{i + 1}.</span>}
            <AccountLink id={tx.source_account_id} /> <span aria-hidden="true">→</span> <AccountLink id={tx.destination_account_id} />
            <span className="tabular font-medium">{formatAmount(tx.amount)} {tx.currency}</span>
            <span className="text-ink-2">{formatDateTime(tx.timestamp)}</span>
            <span className="font-mono text-xs text-ink-3">{tx.transaction_id}</span>
          </li>
        ))}
      </ol>
      {isPath && <p className="mt-2 text-xs text-ink-3">{t.caseWorkspace.pathCaveat}</p>}
    </li>
  );
}

export function CaseWorkspace({ caseId }: { caseId: string }) {
  const { lang, t } = useI18n();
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
        <PageHeader title={missing ? t.caseWorkspace.notFound : t.caseWorkspace.caseFallback} back={<Link href="/investigations" className="text-accent hover:underline">{t.caseWorkspace.back}</Link>} />
        {missing ? <EmptyState title={t.caseWorkspace.missingTitle(caseId)}>{t.caseWorkspace.missingBody}</EmptyState> : <ErrorState error={error} onRetry={reload} />}
      </>
    );
  }
  if (!data) return <LoadingBlock rows={8} label={t.caseWorkspace.loading} />;

  const c = data.investigation;
  const columns: Column<Account>[] = [
    { key: "id", header: t.accounts.colAccount, cell: (a) => <AccountLink id={a.account_id} /> },
    { key: "risk", header: t.accounts.colLevel, cell: (a) => <RiskBadge level={a.account.risk_level} /> },
    { key: "score", header: t.accounts.colScore, cell: (a) => <RiskScore score={a.account.risk_score} level={a.account.risk_level} /> },
    { key: "flags", header: t.accounts.colFlags, className: "min-w-56", cell: (a) => <span className="text-sm text-ink-2">{a.account.flags.filter((f) => f !== "NO_STRONG_RULE_SIGNAL").map((f) => flagLabel(f, lang)).join(", ") || t.common.none}</span> },
    { key: "rm", header: "", cell: (a) => <Button size="sm" variant="ghost" disabled={accountsAction.busy} onClick={() => accountsAction.run(() => api.removeCaseAccount(caseId, a.account_id))} aria-label={`${t.common.remove} ${a.account_id}`}><Trash2 size={14} aria-hidden="true" /> {t.common.remove}</Button> },
  ];

  const txEvidence = data.evidence.filter((e) => e.kind === "transaction");
  const pathEvidence = data.evidence.filter((e) => e.kind === "path");

  return (
    <>
      <div className="no-print">
        <PageHeader
          back={<Link href="/investigations" className="text-accent hover:underline">{t.caseWorkspace.back}</Link>}
          title={c.title}
          subtitle={<><span className="font-mono text-sm">{c.id}</span> · {t.caseWorkspace.opened} {formatDateTime(c.created_at)} · {t.caseWorkspace.dataSource} <span className="font-mono text-sm">{c.data_source}</span></>}
          actions={<Button variant="primary" onClick={() => setShowReport((v) => !v)}>{showReport ? t.caseWorkspace.hideReport : t.caseWorkspace.generateReport}</Button>}
        />
      </div>

      <div className="space-y-6">
        {!data.dataset_matches_case && (
          <Notice tone="warning" title={t.caseWorkspace.diffDatasetTitle} className="no-print">
            {t.caseWorkspace.diffDatasetBody(c.data_source, data.current_data_source)}
          </Notice>
        )}

        {showReport && <CaseReport brief={data} />}

        <div className="no-print space-y-6">
          <Card
            title={t.caseWorkspace.detailsTitle}
            action={!editing ? <Button size="sm" onClick={() => { setTitle(c.title); setDescription(c.description); setEditing(true); }}>{t.common.edit}</Button> : undefined}
          >
            {editing ? (
              <form className="space-y-3" onSubmit={async (e) => { e.preventDefault(); if (await caseAction.run(() => api.updateInvestigation(caseId, { title: title.trim(), description: description.trim() }))) setEditing(false); }}>
                <Field label={t.investigations.colTitle}>{(id) => <TextInput id={id} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />}</Field>
                <Field label={t.createCase.descLabel}>{(id) => <TextArea id={id} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />}</Field>
                <div className="flex gap-2"><Button type="submit" variant="primary" disabled={caseAction.busy}>{t.common.save}</Button><Button onClick={() => setEditing(false)}>{t.common.cancel}</Button></div>
              </form>
            ) : (
              <div className="space-y-3">
                <p className="text-ink-2">{c.description || t.caseWorkspace.noDesc}</p>
                <div className="max-w-xs">
                  <Field label={t.caseWorkspace.statusLabel} hint={t.caseWorkspace.statusHint}>
                    {(id) => (
                      <Select id={id} value={c.status} disabled={caseAction.busy} onChange={(e) => caseAction.run(() => api.updateInvestigation(caseId, { status: e.target.value as CaseStatus }))}>
                        {(Object.keys(CASE_STATUS_LABELS) as CaseStatus[]).map((s) => <option key={s} value={s}>{caseStatusLabel(s, lang)}</option>)}
                      </Select>
                    )}
                  </Field>
                </div>
              </div>
            )}
            {caseAction.error && <p role="alert" className="mt-2 text-sm text-high">{caseAction.error}</p>}
          </Card>

          <Card title={t.caseWorkspace.accountsTitle} description={t.caseWorkspace.accountsDesc}>
            {data.accounts.length === 0 ? (
              <EmptyState title={t.caseWorkspace.accountsEmptyTitle}>{t.caseWorkspace.accountsEmptyBody}</EmptyState>
            ) : (
              <DataTable caption={t.caseWorkspace.accountsTitle} columns={columns} rows={data.accounts} rowKey={(a) => a.account_id} />
            )}
            <form className="mt-4 flex flex-wrap items-end gap-2" onSubmit={async (e) => { e.preventDefault(); if (accountId.trim() && (await accountsAction.run(() => api.addCaseAccount(caseId, accountId.trim())))) setAccountId(""); }}>
              <div className="w-64"><Field label={t.caseWorkspace.addAccountById}>{(id) => <TextInput id={id} value={accountId} onChange={(e) => setAccountId(e.target.value)} placeholder="ACC000123" />}</Field></div>
              <Button type="submit" disabled={!accountId.trim() || accountsAction.busy}>{t.caseWorkspace.addAccountBtn}</Button>
            </form>
            {accountsAction.error && <p role="alert" className="mt-2 text-sm text-high">{accountsAction.error}</p>}
          </Card>

          <Card title={t.caseWorkspace.evidenceTitle} description={t.caseWorkspace.evidenceDesc}>
            <h3 className="mb-2 text-base font-semibold">{t.caseWorkspace.txHeading}</h3>
            {txEvidence.length === 0 ? <p className="text-sm text-ink-2">{t.caseWorkspace.txEmpty}</p> : (
              <ul className="space-y-3">{txEvidence.map((ev) => <EvidenceCard key={ev.evidence_id} ev={ev} busy={evidenceAction.busy} onRemove={() => evidenceAction.run(() => api.removeEvidence(caseId, ev.evidence_id))} />)}</ul>
            )}
            <h3 className="mb-2 mt-5 text-base font-semibold">{t.caseWorkspace.pathsHeading}</h3>
            {pathEvidence.length === 0 ? <p className="text-sm text-ink-2">{t.caseWorkspace.pathsEmpty}</p> : (
              <ul className="space-y-3">{pathEvidence.map((ev) => <EvidenceCard key={ev.evidence_id} ev={ev} busy={evidenceAction.busy} onRemove={() => evidenceAction.run(() => api.removeEvidence(caseId, ev.evidence_id))} />)}</ul>
            )}
            <form className="mt-5 grid gap-2 border-t border-line pt-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={async (e) => { e.preventDefault(); if (txId.trim() && (await evidenceAction.run(() => api.addEvidence(caseId, { kind: "transaction", transaction_ids: [txId.trim()], note: txNote.trim() || undefined })))) { setTxId(""); setTxNote(""); } }}>
              <Field label={t.caseWorkspace.addTxById}>{(id) => <TextInput id={id} value={txId} onChange={(e) => setTxId(e.target.value)} placeholder="TX000000123" />}</Field>
              <Field label={t.caseWorkspace.whyMatters}>{(id) => <TextInput id={id} value={txNote} onChange={(e) => setTxNote(e.target.value)} maxLength={1000} />}</Field>
              <Button type="submit" disabled={!txId.trim() || evidenceAction.busy}>{t.caseWorkspace.addEvidenceBtn}</Button>
            </form>
            {evidenceAction.error && <p role="alert" className="mt-2 text-sm text-high">{evidenceAction.error}</p>}
          </Card>

          <Card title={t.caseWorkspace.notesTitle}>
            <form className="space-y-2" onSubmit={async (e) => { e.preventDefault(); if (note.trim() && (await notesAction.run(() => api.addNote(caseId, note.trim())))) setNote(""); }}>
              <Field label={t.caseWorkspace.addNoteLabel}>{(id) => <TextArea id={id} value={note} onChange={(e) => setNote(e.target.value)} maxLength={5000} placeholder={t.caseWorkspace.notePlaceholder} />}</Field>
              <Button type="submit" variant="primary" disabled={!note.trim() || notesAction.busy}>{t.caseWorkspace.saveNote}</Button>
            </form>
            {notesAction.error && <p role="alert" className="mt-2 text-sm text-high">{notesAction.error}</p>}
            {data.notes.length === 0 ? <p className="mt-4 text-sm text-ink-2">{t.caseWorkspace.noNotes}</p> : (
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

          <Card title={t.caseWorkspace.deleteTitle} description={t.caseWorkspace.deleteDesc}>
            {confirmDelete ? (
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm">{t.caseWorkspace.deleteConfirm(c.id)}</p>
                <Button variant="danger" disabled={caseAction.busy} onClick={async () => { if (await caseAction.run(() => api.deleteInvestigation(caseId))) router.push("/investigations"); }}>{t.caseWorkspace.yesDelete}</Button>
                <Button onClick={() => setConfirmDelete(false)}>{t.caseWorkspace.keepIt}</Button>
              </div>
            ) : (
              <Button variant="danger" onClick={() => setConfirmDelete(true)}><Trash2 size={14} aria-hidden="true" /> {t.caseWorkspace.deleteBtn}</Button>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
