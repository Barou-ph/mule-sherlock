"use client";

import { PageHeader } from "@/components/ui/Card";
import { Notice } from "@/components/ui/States";
import { DatasetList } from "@/features/data/DatasetList";
import { QualityPanel } from "@/features/data/QualityPanel";
import { UploadPanel } from "@/features/data/UploadPanel";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";
import { useI18n } from "@/lib/i18n/useLang";

export function DataView() {
  const { t } = useI18n();
  const datasets = useApi("datasets", (signal) => api.datasets({ signal }));
  const quality = useApi("quality", (signal) => api.quality({ signal }));

  // After an upload or a dataset switch, everything that depends on the active dataset is fetched again.
  function changed() {
    datasets.reload();
    quality.reload();
  }

  return (
    <>
      <PageHeader title={t.dataPage.title} subtitle={t.dataPage.subtitle} />
      <div className="space-y-6">
        <Notice>{t.dataPage.notice}</Notice>
        <DatasetList data={datasets.data} error={datasets.error} onReload={datasets.reload} onChanged={changed} />
        <UploadPanel onChanged={changed} />
        <section aria-labelledby="quality-heading" className="space-y-3">
          <h2 id="quality-heading" className="text-2xl font-semibold">{t.dataPage.qualityHeading}</h2>
          <QualityPanel data={quality.data} error={quality.error} onRetry={quality.reload} />
        </section>
      </div>
    </>
  );
}
