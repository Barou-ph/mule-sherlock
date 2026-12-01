import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingBlock } from "@/components/ui/States";
import { AccountsView } from "@/features/accounts/AccountsView";

export const metadata: Metadata = { title: "Suspicious accounts" };

export default function Page() {
  return (
    <Suspense fallback={<LoadingBlock rows={8} label="Loading accounts" />}>
      <AccountsView />
    </Suspense>
  );
}
