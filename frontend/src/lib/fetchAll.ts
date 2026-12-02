import { api } from "@/lib/api/endpoints";
import type { Transaction } from "@/lib/api/schemas";

/** All transactions of one account, oldest first, fetched page by page up to `cap`. */
export async function fetchAccountTransactions(
  accountId: string,
  signal: AbortSignal,
  cap = 1000,
): Promise<{ items: Transaction[]; total: number; capped: boolean }> {
  const items: Transaction[] = [];
  let total = 0;
  for (let page = 1; items.length < cap; page += 1) {
    const res = await api.transactions({ account_id: accountId, sort: "timestamp", order: "asc", page, page_size: 200 }, { signal });
    total = res.total;
    items.push(...res.items);
    if (items.length >= total || res.items.length === 0) break;
  }
  return { items: items.slice(0, cap), total, capped: total > cap };
}
