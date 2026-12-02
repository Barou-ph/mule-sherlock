"use client";

import { FolderPlus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Card";
import { Field, Select } from "@/components/ui/Form";
import { EmptyState, ErrorState, LoadingBlock, Notice } from "@/components/ui/States";
import { DataTable, Pagination, type Column } from "@/components/ui/Table";
import { CreateCaseForm } from "@/features/investigations/CreateCaseForm";
import { StatusBadge } from "@/features/investigations/StatusBadge";
import { api } from "@/lib/api/endpoints";
import type { CaseStatus, Investigation } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { useUrlState } from "@/lib/hooks/useUrlState";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { CASE_STATUS_LABELS, caseStatusLabel } from "@/lib/labels";

const PAGE_SIZE = 20;

export function InvestigationsView() {
  const { lang, t } = useI18n();
  const url = useUrlState();
  const status = url.get("status") as CaseStatus | "";
  const page = Math.max(1, Number.parseInt(url.get("page", "1"), 10) || 1);
  const [creating, setCreating] = useState(false);
  const { data, error, loading, reload } = useApi(`cases:${status}:${page}`, (signal) =>
    api.investigations({ status, page, page_size: PAGE_SIZE }, { signal }),
  );

  const columns: Column<Investigation>[] = [
    { key: "id", header: t.investigations.colId, cell: (c) => <Link href={`/investigations/${encodeURIComponent(c.id)}`} className="font-mono text-[13px] text-accent hover:underline">{c.id}</Link> },
    { key: "title", header: t.investigations.colTitle, className: "min-w-56", cell: (c) => <Link href={`/investigations/${encodeURIComponent(c.id)}`} className="font-medium hover:underline">{c.title}</Link> },
    { key: "status", header: t.investigations.colStatus, cell: (c) => <StatusBadge status={c.status} /> },
    { key: "acc", header: t.investigations.colAcc, align: "right", cell: (c) => c.account_ids.length },
    { key: "ev", header: t.investigations.colEv, align: "right", cell: (c) => c.evidence.length },
    { key: "notes", header: t.investigations.colNotes, align: "right", cell: (c) => c.notes.length },
    { key: "upd", header: t.investigations.colUpdated, cell: (c) => <span className="whitespace-nowrap text-ink-2">{formatDateTime(c.updated_at)}</span> },
  ];

  return (
    <>
      <PageHeader
        title={t.investigations.title}
        subtitle={t.investigations.subtitle}
        actions={<Button variant="primary" onClick={() => setCreating(true)}><FolderPlus size={15} aria-hidden="true" /> {t.investigations.newCase}</Button>}
      />
      <div className="space-y-4">
        <Notice>{t.investigations.notice}</Notice>
        {creating && <Card title={t.investigations.newCase}><CreateCaseForm accountIds={[]} onCancel={() => setCreating(false)} /></Card>}
        <div className="max-w-xs">
          <Field label={t.investigations.showCases}>
            {(id) => (
              <Select id={id} value={status} onChange={(e) => url.set({ status: e.target.value })}>
                <option value="">{t.investigations.allStatuses}</option>
                {(Object.keys(CASE_STATUS_LABELS) as CaseStatus[]).map((s) => <option key={s} value={s}>{caseStatusLabel(s, lang)}</option>)}
              </Select>
            )}
          </Field>
        </div>
        {error != null ? (
          <ErrorState error={error} onRetry={reload} />
        ) : !data ? (
          <LoadingBlock rows={5} label={t.investigations.loading} />
        ) : data.items.length === 0 ? (
          <EmptyState title={status ? t.investigations.emptyFiltered : t.investigations.emptyNone} action={!creating ? <Button variant="primary" onClick={() => setCreating(true)}>{t.investigations.firstCase}</Button> : undefined}>
            {status ? t.investigations.emptyFilteredBody : t.investigations.emptyNoneBody}
          </EmptyState>
        ) : (
          <>
            <DataTable caption={t.investigations.title} columns={columns} rows={data.items} rowKey={(c) => c.id} busy={loading} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={(p) => url.set({ page: p }, { resetPage: false })} noun="cases" />
          </>
        )}
      </div>
    </>
  );
}
