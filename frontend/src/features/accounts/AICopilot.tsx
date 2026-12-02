"use client";

import { useState, type FormEvent } from "react";
import { Bot, Send } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { TextArea } from "@/components/ui/Form";
import { Notice } from "@/components/ui/States";
import { api } from "@/lib/api/endpoints";
import { errorMessage } from "@/lib/api/client";
import type { AIInvestigation } from "@/lib/api/schemas";

const DEFAULT_QUESTION = "Analyze this account's transaction behavior. Identify suspicious patterns, explain the supporting evidence, cite transaction IDs, and state limitations.";

export function AICopilot({ accountId }: { accountId: string }) {
  const [question, setQuestion] = useState(DEFAULT_QUESTION);
  const [result, setResult] = useState<AIInvestigation | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (question.trim().length < 5 || busy) return;
    setBusy(true);
    setFailure(null);
    setResult(null);
    try {
      setResult(await api.askAccount(accountId, question.trim()));
    } catch (error) {
      setFailure(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title={<span className="inline-flex items-center gap-2"><Bot size={18} aria-hidden="true" /> Sherlock AI investigation copilot</span>}
      description="Evidence-grounded analysis from the backend. AI output is advisory and requires analyst review.">
      <form className="space-y-3" onSubmit={submit}>
        <TextArea aria-label="Investigation question" value={question} onChange={(e) => setQuestion(e.target.value)} rows={3} maxLength={2000} />
        <div className="flex justify-end">
          <Button type="submit" disabled={busy || question.trim().length < 5}>
            <Send size={15} aria-hidden="true" /> {busy ? "Analyzing…" : "Analyze account"}
          </Button>
        </div>
      </form>
      {failure && <Notice tone="warning" title="AI analysis unavailable">{failure} Configure OPENAI_API_KEY on the backend and restart it. No simulated AI response is shown.</Notice>}
      {result && (
        <div className="mt-4 space-y-4 border-t border-line pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-3">
            <span>Live response · {result.model}</span><span>Review priority {result.risk_score}/100 · {result.risk_level}</span>
          </div>
          <p className="whitespace-pre-wrap text-sm leading-6">{result.answer}</p>
          {result.key_findings.length > 0 && <section className="space-y-2">
            <h3 className="font-semibold">Key findings</h3>
            {result.key_findings.map((finding, index) => <article key={`${finding.title}-${index}`} className="rounded-md border border-line p-3">
              <p className="font-medium">{finding.title}</p><p className="mt-1 text-sm text-ink-2">{finding.explanation}</p>
              <p className="mt-2 text-xs text-ink-3">{finding.confidence_label} · Evidence: {finding.evidence_transaction_ids.length ? finding.evidence_transaction_ids.join(", ") : "No transaction IDs cited"}</p>
            </article>)}
          </section>}
          {result.recommended_actions.length > 0 && <section><h3 className="font-semibold">Recommended analyst actions</h3><ul className="mt-1 list-disc space-y-1 pl-5 text-sm">{result.recommended_actions.map((item, i) => <li key={i}>{item}</li>)}</ul></section>}
          {result.limitations.length > 0 && <section><h3 className="font-semibold">Limitations</h3><ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink-2">{result.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul></section>}
          <p className="text-xs text-ink-3">Transaction references are restricted to the evidence supplied to the model. This analysis does not establish intent or guilt.</p>
        </div>
      )}
    </Card>
  );
}
