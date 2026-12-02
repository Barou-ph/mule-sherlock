"use client";

import { PageHeader } from "@/components/ui/Card";
import { Notice } from "@/components/ui/States";
import { DatasetList } from "@/features/data/DatasetList";
import { QualityPanel } from "@/features/data/QualityPanel";
import { UploadPanel } from "@/features/data/UploadPanel";
import { api } from "@/lib/api/endpoints";
import { useApi } from "@/lib/hooks/useApi";

export function DataView() {
  const datasets = useApi("datasets", (signal) => api.datasets({ signal }));
  const quality = useApi("quality", (signal) => api.quality({ signal }));

  // After an upload or a dataset switch, everything that depends on the active dataset is fetched again.
  function changed() {
    datasets.reload();
    quality.reload();
  }

  return (
    <>
      <PageHeader title="Data management" subtitle="Choose which dataset the platform analyses, add your own, and see how clean it is before you trust anything built on it." />
      <div className="space-y-6">
        <Notice>
          The platform is built for synthetic or properly authorized, anonymized records. It never asks for bank credentials, and uploaded files stay on the machine running the backend.
        </Notice>
        <DatasetList data={datasets.data} error={datasets.error} onReload={datasets.reload} onChanged={changed} />
        <UploadPanel onChanged={changed} />
        <section aria-labelledby="quality-heading" className="space-y-3">
          <h2 id="quality-heading" className="text-2xl font-semibold">Data quality of the active dataset</h2>
          <QualityPanel data={quality.data} error={quality.error} onRetry={quality.reload} />
        </section>
      </div>
    </>
  );
}
