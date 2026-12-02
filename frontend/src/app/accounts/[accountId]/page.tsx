import type { Metadata } from "next";
import { Suspense } from "react";
import { LoadingBlock } from "@/components/ui/States";
import { AccountDetailView } from "@/features/accounts/AccountDetailView";

export const metadata: Metadata = { title: "Account investigation" };

export default function Page({ params }: PageProps<"/accounts/[accountId]">) {
  return (
    <Suspense fallback={<LoadingBlock rows={8} label="Loading account" />}>
      <Loader params={params} />
    </Suspense>
  );
}

async function Loader({ params }: { params: PageProps<"/accounts/[accountId]">["params"] }) {
  const { accountId } = await params;
  return <AccountDetailView accountId={decodeURIComponent(accountId)} />;
}
