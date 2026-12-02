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
import { CASE_STATUS_LABELS } from "@/lib/labels";

const PAGE_SIZE = 20;

const COLUMNS: Column<Investigation>[] = [
  { key: "id", header: "Case", cell: (c) => <Link href={`/investigations/${encodeURIComponent(c.id)}`} className="font-mono text-[13px] text-accent hover:underline">{c.id}</Link> },
  { key: "title", header: "Title", className: "min-w-56", cell: (c) => <Link href={`/investigations/${encodeURIComponent(c.id)}`} className="font-medium hover:underline">{c.title}</Link> },
  { key: "status", header: "Status", cell: (c) => <StatusBadge status={c.status} /> },
  { key: "acc", header: "Accounts", align: "right", cell: (c) => c.account_ids.length },
  { key: "ev", header: "Evidence", align: "right", cell: (c) => c.evidence.length },
  { key: "notes", header: "Notes", align: "right", cell: (c) => c.notes.length },
  { key: "upd", header: "Updated", cell: (c) => <span className="whitespace-nowrap text-ink-2">{formatDateTime(c.updated_at)}</span> },
];

export function InvestigationsView() {
  const url = useUrlState();
  const status = url.get("status") as CaseStatus | "";
  const page = Math.max(1, Number.parseInt(url.get("page", "1"), 10) || 1);
  const [creating, setCreating] = useState(false);
  const { data, error, loading, reload } = useApi(`cases:${status}:${page}`, (signal) =>
    api.investigations({ status, page, page_size: PAGE_SIZE }, { signal }),
  );

  return (
    <>
      <PageHeader
        title="Investigations"
        subtitle="Cases keep the accounts, evidence and notes for one line of enquiry together, and turn them into a report a reviewer can read."
        actions={<Button variant="primary" onClick={() => setCreating(true)}><FolderPlus size={15} aria-hidden="true" /> New case</Button>}
      />
      <div className="space-y-4">
        <Notice>Cases are stored on the machine running the backend and are visible to anyone using this instance. A case status tracks your review workflow. It is not a finding about anyone.</Notice>
        {creating && <Card title="New case"><CreateCaseForm accountIds={[]} onCancel={() => setCreating(false)} /></Card>}
        <div className="max-w-xs">
          <Field label="Show cases">
            {(id) => (
              <Select id={id} value={status} onChange={(e) => url.set({ status: e.target.value })}>
                <option value="">All statuses</option>
                {(Object.keys(CASE_STATUS_LABELS) as CaseStatus[]).map((s) => <option key={s} value={s}>{CASE_STATUS_LABELS[s]}</option>)}
              </Select>
            )}
          </Field>
        </div>
        {error != null ? (
          <ErrorState error={error} onRetry={reload} />
        ) : !data ? (
          <LoadingBlock rows={5} label="Loading cases" />
        ) : data.items.length === 0 ? (
          <EmptyState title={status ? "No cases with this status" : "No cases yet"} action={!creating ? <Button variant="primary" onClick={() => setCreating(true)}>Start your first case</Button> : undefined}>
            {status ? "Choose another status to see other cases." : "Start a case here, or add an account to a case from its page or from the accounts list."}
          </EmptyState>
        ) : (
          <>
            <DataTable caption="Investigation cases" columns={COLUMNS} rows={data.items} rowKey={(c) => c.id} busy={loading} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={(p) => url.set({ page: p }, { resetPage: false })} noun="cases" />
          </>
        )}
      </div>
    </>
  );
}
