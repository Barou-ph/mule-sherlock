import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingBlock } from "@/components/ui/States";
import { InvestigationsView } from "@/features/investigations/InvestigationsView";

export const metadata: Metadata = { title: "Investigations" };

export default function Page() {
  return (
    <Suspense fallback={<LoadingBlock rows={6} label="Loading cases" />}>
      <InvestigationsView />
    </Suspense>
  );
}
