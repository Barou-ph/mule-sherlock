"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Form";
import { CreateCaseForm } from "@/features/investigations/CreateCaseForm";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { useI18n } from "@/lib/i18n/useLang";

/**
 * Choose an existing open case (or start a new one) and run `onAdd` for it.
 * `newCaseAccounts` are the accounts a newly created case starts with.
 */
export function CasePicker({
  actionLabel,
  onAdd,
  newCaseAccounts,
  newCaseTitle,
  allowNew = true,
}: {
  actionLabel: string;
  onAdd: (caseId: string) => Promise<void>;
  newCaseAccounts: string[];
  newCaseTitle: string;
  /** Offer 'Start a new case'. Off when the action cannot be applied to a brand-new case. */
  allowNew?: boolean;
}) {
  const { t } = useI18n();
  const { data, error, reload } = useApi("case-picker", (signal) => api.investigations({ page_size: 100 }, { signal }));
  const [chosen, setChosen] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string; caseId?: string } | null>(null);
  const [creating, setCreating] = useState(false);

  const cases = (data?.items ?? []).filter((c) => c.status !== "closed");
  const target = chosen || cases[0]?.id || "";

  async function add() {
    if (!target) return;
    setBusy(true);
    setMessage(null);
    try {
      await onAdd(target);
      setMessage({ tone: "ok", text: t.casePicker.addedTo, caseId: target });
      reload();
    } catch (e) {
      setMessage({ tone: "error", text: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  }

  if (creating) return <CreateCaseForm accountIds={newCaseAccounts} defaultTitle={newCaseTitle} onCancel={() => setCreating(false)} />;

  return (
    <div className="w-72 space-y-2 text-sm">
      {error != null ? (
        <p role="alert" className="text-high">{errorMessage(error)}</p>
      ) : cases.length === 0 ? (
        <p className="text-ink-2">{data ? t.casePicker.noOpen : t.casePicker.loading}</p>
      ) : (
        <>
          <label className="block font-medium" htmlFor="case-picker-select">{t.casePicker.openCase}</label>
          <Select id="case-picker-select" value={target} onChange={(e) => setChosen(e.target.value)}>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.id} · {c.title}</option>)}
          </Select>
          <Button variant="primary" size="sm" onClick={add} disabled={busy || !target}>{busy ? t.casePicker.adding : actionLabel}</Button>
        </>
      )}
      {allowNew && <div><Button size="sm" variant="ghost" onClick={() => setCreating(true)}>{t.casePicker.startNew}</Button></div>}
      {message?.tone === "ok" && (
        <p role="status" className="text-low">
          {message.text} <Link className="underline" href={`/investigations/${encodeURIComponent(message.caseId!)}`}>{message.caseId}</Link>.
        </p>
      )}
      {message?.tone === "error" && <p role="alert" className="text-high">{message.text}</p>}
    </div>
  );
}
