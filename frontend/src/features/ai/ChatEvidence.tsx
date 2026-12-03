"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { AIInvestigation } from "@/lib/api/schemas";
import { useI18n } from "@/lib/i18n/useLang";

export function ChatEvidence({ investigation }: { investigation: AIInvestigation }) {
  const { lang, t } = useI18n();
  const result = investigation.query_result;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [caseId, setCaseId] = useState<string>();
  const [error, setError] = useState<string>();
  if (!result || result.account_ids.length === 0) return null;
  const query = result;
  const title = investigation.question?.trim().slice(0, 180) || t.copilot.prepareDraft;

  function prepareDraft() {
    setDraft([investigation.answer, investigation.interpretation,
      ...investigation.recommended_actions, ...investigation.limitations].filter(Boolean).join("\n\n").slice(0, 4650));
    setEditing(true);
  }

  async function saveDraft() {
    if (!draft.trim() || saving || caseId) return;
    setSaving(true);
    setError(undefined);
    const pathIds = new Set(query.paths.flat());
    const provenance = `${t.copilot.draftSource} ${query.data_source} · ${investigation.ai_generated ? investigation.model : t.copilot.datasetMode}`;
    const ranking = investigation.ranking_model_version ? `\n${t.copilot.rankingModel} ${investigation.ranking_model_version}` : "";
    try {
      const saved = await api.createInvestigation({
        title,
        description: `${draft.trim()}\n\n${provenance}${ranking}`,
        account_ids: query.account_ids,
        expected_data_source: query.data_source,
        evidence: [
          ...query.paths.map((ids) => ({ kind: "path" as const, transaction_ids: ids })),
          ...query.transactions.filter((row) => !pathIds.has(row.transaction_id))
            .map((row) => ({ kind: "transaction" as const, transaction_ids: [row.transaction_id] })),
        ],
      });
      setCaseId(saved.id);
      setEditing(false);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-3 border-t border-line pt-3 text-xs">
      <div className="flex flex-wrap gap-1.5">
        {query.account_ids.map((id) => (
          <Link key={id} className="break-all rounded-md border border-line bg-surface-2 px-2 py-1 font-semibold text-accent hover:underline"
            href={`/accounts/${encodeURIComponent(id)}`}>
            {id}
          </Link>
        ))}
      </div>
      {query.paths.length > 0 && (
        <ol aria-label={t.copilot.trace} className="list-decimal space-y-1 pl-4">
          {query.paths.map((ids) => <li key={ids.join("/")} className="break-words">{ids.join(" → ")}</li>)}
        </ol>
      )}
      {query.transactions.length > 0 && (
        <div className="space-y-1.5">
          <h4 className="font-semibold text-ink-2">{t.copilot.evidenceTx}</h4>
          {query.transactions.map((tx) => (
            <details key={tx.transaction_id} className="rounded-md border border-line p-2">
              <summary className="cursor-pointer break-all font-mono text-accent">{tx.transaction_id}</summary>
              <p className="mt-1 break-words">{tx.source_account_id} → {tx.destination_account_id}</p>
              <p className="text-ink-2">{new Intl.NumberFormat(lang, { maximumFractionDigits: 2 }).format(tx.amount)} {tx.currency}</p>
              {tx.timestamp && <time dateTime={tx.timestamp} className="text-ink-3">{tx.timestamp}</time>}
            </details>
          ))}
        </div>
      )}
      {caseId ? (
        <Link href={`/investigations/${encodeURIComponent(caseId)}`} className="font-semibold text-accent hover:underline">
          {t.copilot.openCase} {caseId}
        </Link>
      ) : editing ? (
        <div className="space-y-2">
          <textarea aria-label={t.copilot.prepareDraft} value={draft} onChange={(event) => setDraft(event.target.value)}
            rows={5} maxLength={4650} className="w-full rounded-lg border border-line bg-surface p-2" />
          {error && <p role="alert" className="text-high">{error}</p>}
          <Button size="sm" onClick={() => void saveDraft()} disabled={saving || !draft.trim()}>{t.copilot.saveDraft}</Button>
        </div>
      ) : <Button size="sm" onClick={prepareDraft}>{t.copilot.prepareDraft}</Button>}
    </div>
  );
}
