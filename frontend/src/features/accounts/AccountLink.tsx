import Link from "next/link";

export function AccountLink({ id, className }: { id: string; className?: string }) {
  return (
    <Link href={`/accounts/${encodeURIComponent(id)}`} className={`font-mono text-[13px] text-accent underline-offset-2 hover:underline ${className ?? ""}`}>
      {id}
    </Link>
  );
}
