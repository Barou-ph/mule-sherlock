import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingBlock } from "@/components/ui/States";
import { CaseWorkspace } from "@/features/investigations/CaseWorkspace";

export const metadata: Metadata = { title: "Investigation workspace" };

export default function Page({ params }: PageProps<"/investigations/[caseId]">) {
  return (
    <Suspense fallback={<LoadingBlock rows={8} label="Loading case" />}>
      <Loader params={params} />
    </Suspense>
  );
}

async function Loader({ params }: { params: PageProps<"/investigations/[caseId]">["params"] }) {
  const { caseId } = await params;
  return <CaseWorkspace caseId={decodeURIComponent(caseId)} />;
}
