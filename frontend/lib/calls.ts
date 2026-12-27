// State of the call list: which list, group, order and open customer.
// Shared by the page (first render) and its client component (updates).
import type { CallList, CallSort } from "@/lib/types";

export type ListTab = "week" | CallList; // week: the first calls of the list "call"
export type CallState = {
  list: ListTab;
  segment: number | null; // null: every group
  sort: CallSort;
  customer: number | null; // customer card open, if any
};

export const PAGE_SIZE = 25; // rows added by "Show more"
const TABS: ListTab[] = ["week", "call", "lost", "one_order"];
const SORTS: CallSort[] = ["rank", "spent", "recent"];
// Words used in the address by the previous version of the page
const OLD_LISTS: Record<string, ListTab> = { now: "call" };
const OLD_SORTS: Record<string, CallSort> = { spend: "spent", stake: "rank" };

type Param = string | string[] | undefined;

/** First value of a search parameter ("?a=1&a=2" → "1"). */
function first(value: Param): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

/** "16754" → 16754; anything but digits → null. */
function parseNumber(value: Param): number | null {
  const text = first(value);
  return text !== undefined && /^\d{1,9}$/.test(text) ? Number(text) : null;
}

/** Search parameters → state, every value checked. */
export function parseCalls(params: Record<string, Param>): CallState {
  const segment = parseNumber(params.segment);
  const list = first(params.list) ?? first(params.group) ?? "";
  const sort = first(params.sort) ?? "";
  return {
    // A link to one group shows all its customers to call, not only this week's
    list:
      TABS.find((tab) => tab === list) ??
      OLD_LISTS[list] ??
      (segment === null ? "week" : "call"),
    segment,
    sort: SORTS.find((key) => key === sort) ?? OLD_SORTS[sort] ?? "rank",
    customer: parseNumber(params.customer),
  };
}

/** State → "?list=lost&segment=2" for the address bar; defaults are left out. */
export function callsSearch(state: CallState): string {
  const params = new URLSearchParams();
  const byDefault = state.segment === null ? "week" : "call";
  if (state.list !== byDefault) params.set("list", state.list);
  if (state.segment !== null) params.set("segment", String(state.segment));
  if (state.sort !== "rank") params.set("sort", state.sort);
  if (state.customer !== null) params.set("customer", String(state.customer));
  const text = params.toString();
  return text ? `?${text}` : "";
}

/** Query of the CSV file: the same list, without limit. */
export function callsExportQuery(state: CallState): string {
  const params = new URLSearchParams({ list: state.list === "week" ? "call" : state.list });
  if (state.list === "week") params.set("this_week", "true");
  if (state.segment !== null) params.set("segment", String(state.segment));
  params.set("sort", state.sort);
  return `?${params}`;
}

/** Query of GET /calls. */
export function callsQuery(state: CallState, limit: number): string {
  return `${callsExportQuery(state)}&limit=${limit}`;
}
