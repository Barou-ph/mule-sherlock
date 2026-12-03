"use client";

import { AlertTriangle, Bot, Eraser, Send, Sparkles, User } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Form";
import { RiskBadge } from "@/components/ui/Risk";
import { cn } from "@/components/ui/cn";
import { errorMessage } from "@/lib/api/client";
import { api } from "@/lib/api/endpoints";
import type { AIInvestigation, Account } from "@/lib/api/schemas";
import { useApi } from "@/lib/hooks/useApi";
import { useI18n } from "@/lib/i18n/useLang";
import { riskLabel } from "@/lib/risk";
import { ChatEvidence } from "./ChatEvidence";

interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "error";
  text: string;
  scopeLabel?: string;
  investigation?: AIInvestigation;
}

interface SherlockChatPanelProps {
  /** Fixed account ID (e.g. on /accounts/[id]); when omitted/null, defaults to system overview or selector. */
  accountId?: string | null;
  /** Optional list of top risky accounts when embedded in the global widget. */
  accountOptions?: Account[];
  /** Called when user picks an account scope in the global widget. */
  onAccountChange?: (accountId: string | null) => void;
  /** Compact height mode for floating drawer vs expanded card. */
  compact?: boolean;
}

export function SherlockChatPanel({
  accountId = null,
  accountOptions,
  onAccountChange,
  compact = false,
}: SherlockChatPanelProps) {
  const { lang, t } = useI18n();
  const { data: aiStatus, error: statusError, loading: statusLoading, reload: retryStatus } = useApi(
    "ai-status", (signal) => api.aiStatus({ signal }),
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, busy]);

  const prompts = accountId ? t.copilot.promptsAccount : t.copilot.promptsOverview;
  const welcomeText = accountId ? t.copilot.welcomeAccount(accountId) : t.copilot.welcomeOverview;
  const trimmed = input.trim();
  const configured = !statusLoading && statusError == null && aiStatus?.configured;
  const statusLabel = statusError != null
    ? t.copilot.statusError
    : statusLoading || !aiStatus
      ? t.copilot.statusChecking
      : configured
        ? t.copilot.statusOnline(aiStatus.model ?? "OpenAI")
        : t.copilot.datasetMode;

  async function sendQuestion(rawText: string) {
    const question = rawText.trim();
    if (question.length < 5 || busy) return;

    const scopeLabel = accountId ?? t.copilot.scopeOverview;
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      role: "user",
      text: question,
      scopeLabel,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setBusy(true);

    try {
      const res = accountId
        ? await api.askAccount(accountId, question, { language: lang })
        : await api.askOverview(question, { language: lang });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: "assistant",
          text: res.answer,
          scopeLabel,
          investigation: res,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: "error",
          text: errorMessage(err),
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void sendQuestion(input);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      if (trimmed.length >= 5 && !busy) {
        void sendQuestion(input);
      }
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col gap-3">
      {/* Top bar: AI connection status + optional context switcher + clear button */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2.5 py-1 text-xs font-medium">
          <span
            className={cn(
              "inline-block h-2 w-2 rounded-full",
              statusLoading ? "bg-ink-3" : configured ? "animate-pulse-dot bg-low" : "bg-medium",
            )}
            aria-hidden="true"
          />
          <span className="text-ink-2">{statusLabel}</span>
        </div>

        <div className="flex items-center gap-2">
          {accountOptions && onAccountChange && (
            <Select
              aria-label={t.copilot.contextLabel}
              value={accountId ?? ""}
              onChange={(e) => onAccountChange(e.target.value || null)}
              className="max-w-[200px] py-1 text-xs"
            >
              <option value="">{t.copilot.scopeOverview}</option>
              {accountOptions.map((acc) => (
                <option key={acc.account_id} value={acc.account_id}>
                  {t.copilot.accountOption(acc.account_id, acc.risk_score)}
                </option>
              ))}
            </Select>
          )}
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => setMessages([])}
              className="inline-flex items-center gap-1 rounded-lg border border-line px-2 py-1 text-xs font-medium text-ink-2 transition-colors hover:bg-surface-2 hover:text-ink"
            >
              <Eraser size={13} aria-hidden="true" />
              {t.copilot.clearChat}
            </button>
          )}
        </div>
      </div>

      {statusError != null && (
        <div role="alert" className="flex items-center justify-between gap-2 rounded-xl border border-medium/35 bg-medium-soft/60 px-3 py-2 text-xs text-ink">
          <p>{errorMessage(statusError)}</p>
          <Button size="sm" onClick={retryStatus}>{t.common.retry}</Button>
        </div>
      )}

      {/* Conversation Feed */}
      <div
        ref={listRef}
        className={cn(
          "flex-1 space-y-3 overflow-y-auto rounded-xl border border-line bg-surface-2/50 p-3",
          compact ? "min-h-[240px]" : "max-h-[460px] min-h-[260px]",
        )}
      >
        {/* Welcome / Starter Bubble */}
        <div className="flex items-start gap-2.5">
          <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#a50064] to-[#d82d8b] text-white shadow-xs">
            <Bot size={15} aria-hidden="true" />
          </span>
          <div className="max-w-[90%] space-y-2 rounded-2xl rounded-tl-sm border border-line bg-surface px-3.5 py-2.5 text-sm shadow-xs">
            <p className="leading-relaxed text-ink">{welcomeText}</p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {prompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={busy}
                  onClick={() => void sendQuestion(prompt)}
                  className="inline-flex items-center gap-1 rounded-full border border-accent/25 bg-accent-soft/75 px-2.5 py-1 text-left text-xs font-medium text-accent transition-colors hover:bg-accent hover:text-accent-ink disabled:opacity-50"
                >
                  <Sparkles size={11} className="shrink-0" aria-hidden="true" />
                  <span>{prompt}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Message History */}
        {messages.map((msg) => {
          if (msg.role === "user") {
            return (
              <div key={msg.id} className="flex items-start justify-end gap-2">
                <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-gradient-to-br from-[#a50064] to-[#d82d8b] px-3.5 py-2.5 text-sm text-white shadow-sm">
                  {msg.scopeLabel && (
                    <span className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-white/75">
                      {msg.scopeLabel}
                    </span>
                  )}
                  <p className="whitespace-pre-wrap leading-relaxed">{msg.text}</p>
                </div>
                <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full border border-line bg-surface text-ink-2">
                  <User size={14} aria-hidden="true" />
                </span>
              </div>
            );
          }

          if (msg.role === "error") {
            return (
              <div key={msg.id} className="flex items-start gap-2.5">
                <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-high-soft text-high">
                  <AlertTriangle size={14} aria-hidden="true" />
                </span>
                <div className="max-w-[90%] rounded-2xl rounded-tl-sm border border-high/35 bg-high-soft/50 px-3.5 py-2.5 text-xs">
                  <p className="font-semibold text-high">{t.copilot.unavailableTitle}</p>
                  <p className="mt-1 text-ink-2">{msg.text}</p>
                </div>
              </div>
            );
          }

          const inv = msg.investigation;
          return (
            <div key={msg.id} className="flex items-start gap-2.5">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#a50064] to-[#d82d8b] text-white shadow-xs">
                <Bot size={15} aria-hidden="true" />
              </span>
              <div className="min-w-0 max-w-[92%] space-y-3 rounded-2xl rounded-tl-sm border border-line bg-surface px-3.5 py-3 text-sm shadow-xs">
                {inv && (
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2 text-[11px] text-ink-3">
                    <span>{t.copilot.modelMeta(inv.ai_generated ? inv.model : t.copilot.datasetMode, inv.risk_score, riskLabel(inv.risk_level, lang))}</span>
                    <RiskBadge level={inv.risk_level} />
                  </div>
                )}

                <p className="whitespace-pre-wrap break-words leading-relaxed text-ink">{msg.text}</p>
                {inv?.interpretation && (
                  <div className="rounded-lg bg-surface-2 p-2.5 text-xs">
                    <h4 className="font-semibold text-ink-2">{t.copilot.interpretation}</h4>
                    <p className="mt-1 whitespace-pre-wrap break-words">{inv.interpretation}</p>
                  </div>
                )}
                {inv && <ChatEvidence investigation={inv} />}

                {inv && inv.key_findings.length > 0 && (
                  <div className="space-y-1.5">
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-ink-2">
                      {t.copilot.keyFindings}
                    </h4>
                    {inv.key_findings.map((finding, idx) => (
                      <div key={`${finding.title}-${idx}`} className="rounded-lg border border-line bg-surface-2/60 p-2.5 text-xs">
                        <p className="font-semibold text-ink">{finding.title}</p>
                        <p className="mt-1 text-ink-2 leading-relaxed">{finding.explanation}</p>
                        <p className="mt-1.5 font-mono text-[11px] text-ink-3">
                          {finding.confidence_label} · {t.copilot.evidenceTx}:{" "}
                          {finding.evidence_transaction_ids.length > 0
                            ? finding.evidence_transaction_ids.join(", ")
                            : t.copilot.noTxCited}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {inv && inv.recommended_actions.length > 0 && (
                  <div className="space-y-1 text-xs">
                    <h4 className="font-semibold uppercase tracking-wide text-ink-2">
                      {t.copilot.recommendedActions}
                    </h4>
                    <ul className="list-disc space-y-1 pl-4 text-ink">
                      {inv.recommended_actions.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {inv && inv.limitations.length > 0 && (
                  <div className="space-y-1 border-t border-line pt-2 text-[11px] text-ink-3">
                    <p className="font-semibold">{t.copilot.limitations}</p>
                    <ul className="list-disc space-y-0.5 pl-4">
                      {inv.limitations.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {/* Typing indicator */}
        {busy && (
          <div className="flex items-start gap-2.5">
            <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#a50064] to-[#d82d8b] text-white shadow-xs">
              <Bot size={15} aria-hidden="true" />
            </span>
            <div className="inline-flex items-center gap-2 rounded-2xl rounded-tl-sm border border-line bg-surface px-3.5 py-2.5 text-xs text-ink-2 shadow-xs">
              <span className="flex items-center gap-1" aria-hidden="true">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-accent [animation-delay:-0.2s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-accent [animation-delay:-0.1s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-accent" />
              </span>
              <span>{t.copilot.thinking}</span>
            </div>
          </div>
        )}
      </div>

      {/* Composer */}
      <form onSubmit={handleSubmit} className="space-y-1.5">
        <div className="flex items-end gap-2">
          <textarea
            aria-label={t.copilot.title}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={compact ? 2 : 2}
            maxLength={2000}
            placeholder={t.copilot.inputPlaceholder}
            className="min-h-[44px] max-h-32 flex-1 resize-none rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-3 focus:border-accent focus:outline-none"
          />
          <Button
            type="submit"
            variant="primary"
            disabled={busy || trimmed.length < 5}
            className="h-[44px] shrink-0 px-3.5"
          >
            <Send size={15} aria-hidden="true" />
            <span>{t.copilot.send}</span>
          </Button>
        </div>
        {input.length > 0 && trimmed.length < 5 && (
          <p className="text-[11px] text-ink-3">{t.copilot.minCharsHint}</p>
        )}
      </form>
    </div>
  );
}
