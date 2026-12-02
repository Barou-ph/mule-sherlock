import type { Metadata } from "next";
import { DataView } from "@/features/data/DataView";

export const metadata: Metadata = { title: "Data management" };

export default function Page() {
  return <DataView />;
}
