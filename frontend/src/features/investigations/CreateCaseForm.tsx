"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Field, TextArea, TextInput } from "@/components/ui/Form";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";

export function CreateCaseForm({
  accountIds,
  onCancel,
  defaultTitle = "",
}: {
  accountIds: string[];
  onCancel?: () => void;
  defaultTitle?: string;
}) {
  const router = useRouter();
  const [title, setTitle] = useState(defaultTitle);
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!title.trim()) {
      setError("Give the case a title.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.createInvestigation({ title: title.trim(), description: description.trim(), account_ids: accountIds });
      router.push(`/investigations/${encodeURIComponent(created.id)}`);
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <Field label="Case title">{(id) => <TextInput id={id} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />}</Field>
      <Field label="Description (optional)" hint="What made these accounts worth a closer look?">
        {(id) => <TextArea id={id} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />}
      </Field>
      <p className="text-sm text-ink-2">{accountIds.length === 0 ? "No accounts yet. You can add them later." : `${accountIds.length} account${accountIds.length === 1 ? "" : "s"} will be added.`}</p>
      {error && <p role="alert" className="text-sm text-high">{error}</p>}
      <div className="flex gap-2">
        <Button type="submit" variant="primary" disabled={busy}>{busy ? "Creating…" : "Create case"}</Button>
        {onCancel && <Button onClick={onCancel} disabled={busy}>Cancel</Button>}
      </div>
    </form>
  );
}
