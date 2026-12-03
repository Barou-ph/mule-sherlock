"use client";

import { Bot } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { SherlockChatPanel } from "@/features/ai/SherlockChatPanel";
import { useI18n } from "@/lib/i18n/useLang";

export function AICopilot({ accountId }: { accountId: string }) {
  const { t } = useI18n();
  return (
    <Card
      title={
        <span className="inline-flex items-center gap-2">
          <Bot size={18} className="text-accent" aria-hidden="true" />
          {t.copilot.title}
        </span>
      }
      description={t.copilot.subtitle}
    >
      <SherlockChatPanel accountId={accountId} />
    </Card>
  );
}
