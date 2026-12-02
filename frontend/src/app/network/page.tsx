import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingBlock } from "@/components/ui/States";
import { NetworkView } from "@/features/network/NetworkView";

export const metadata: Metadata = { title: "Network explorer" };

export default function Page() {
  return (
    <Suspense fallback={<LoadingBlock rows={8} label="Loading network explorer" />}>
      <NetworkView />
    </Suspense>
  );
}
