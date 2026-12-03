"use client";

import { Play } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import { Notice, ErrorState, LoadingBlock, ScoreNotice } from "@/components/ui/States";
import { PageHeader, Stat } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { replaySherlockIntro, SherlockIntro } from "@/components/layout/SherlockIntro";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { formatAmount, formatInt } from "@/lib/format";
import { useI18n } from "@/lib/i18n/useLang";
import { StreamPanel } from "@/features/dashboard/StreamPanel";
import { TopAccounts } from "@/features/dashboard/TopAccounts";

const NetworkPreview = dynamic(() => import("./NetworkPreview").then((module) => module.NetworkPreview));
const PatternCounts = dynamic(() => import("./PatternCounts").then((module) => module.PatternCounts));
const RiskHistogram = dynamic(() => import("./RiskHistogram").then((module) => module.RiskHistogram));
const VolumeChart = dynamic(() => import("./VolumeChart").then((module) => module.VolumeChart));

export function DashboardView() {
  const [streamVersion, setStreamVersion] = useState(0);
  const { data, error, reload } = useApi(`summary:${streamVersion}`, (signal) => api.summary({ signal }));
  const { t } = useI18n();
  const networkSection = useRef<HTMLDivElement>(null);
  const [loadNetwork, setLoadNetwork] = useState(false);
  const hasData = data != null && error == null;

  useEffect(() => {
    const section = networkSection.current;
    if (!section || loadNetwork) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) setLoadNetwork(true);
    }, { rootMargin: "300px" });
    observer.observe(section);
    return () => observer.disconnect();
  }, [hasData, loadNetwork]);

  function handleStreamChanged() {
    setStreamVersion((v) => v + 1);
    window.dispatchEvent(new Event("ms:dataset-changed"));
  }

  return (
    <>
      <SherlockIntro />
      <PageHeader
        badge={
          <span className="inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
            <span className="animate-pulse-dot inline-block h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
            {t.brand.heroBadge}
          </span>
        }
        title={t.dashboard.title}
        subtitle={t.dashboard.subtitle}
        actions={
          <Button variant="secondary" onClick={replaySherlockIntro}>
            <Play size={15} aria-hidden="true" /> {t.intro.replay}
          </Button>
        }
      />
      {error != null ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <LoadingBlock rows={8} label={t.dashboard.loading} />
      ) : (
        <div className="space-y-6">
          {!data.transaction_direction_known && (
            <Notice tone="warning" title={t.dashboard.unknownDirTitle}>
              {t.dashboard.unknownDirBody}
            </Notice>
          )}
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat className="animate-fade-up stagger-1" label={t.dashboard.statAccounts} value={formatInt(data.total_accounts)} hint={t.dashboard.statSource(data.data_source)} />
            <Stat className="animate-fade-up stagger-2" label={t.dashboard.statTx} value={formatInt(data.total_transactions)} hint={t.dashboard.statTotalAmount(formatAmount(data.total_transaction_amount))} />
            <Stat className="animate-fade-up stagger-3" label={t.dashboard.statHigh} value={formatInt(data.high_risk_accounts)} hint={t.dashboard.statMedLow(formatInt(data.medium_risk_accounts), formatInt(data.low_risk_accounts))} />
            <Stat
              className="animate-fade-up stagger-4"
              label={t.dashboard.statHighShare}
              value={`${data.total_accounts ? ((data.high_risk_accounts / data.total_accounts) * 100).toFixed(1) : "0.0"}%`}
              hint={t.dashboard.statHighHint}
            />
          </dl>
          <ScoreNotice />
          <StreamPanel onChanged={handleStreamChanged} />
          <div className="animate-fade-up stagger-2 grid gap-6 xl:grid-cols-2">
            <RiskHistogram summary={data} />
            <PatternCounts summary={data} />
          </div>
          <div className="animate-fade-up stagger-3">
            <VolumeChart refreshKey={streamVersion} />
          </div>
          <div className="animate-fade-up stagger-4 grid gap-6 2xl:grid-cols-2">
            <TopAccounts refreshKey={streamVersion} />
            <div ref={networkSection} className="min-h-[420px]">
              {loadNetwork && <NetworkPreview refreshKey={streamVersion} />}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
