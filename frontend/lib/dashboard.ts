// Figures of the dashboard, computed from the API data.
import type { HandledCustomer, Month, OrderDay, Rule, StatusName, Week } from "@/lib/types";

export type Figure = { value: number; change: number | null }; // change: 0.03 = +3 % in a year
export type MonthFigures = {
  month: string; // "2011-11"
  sales: Figure;
  orders: Figure;
  customers: Figure;
  average: Figure; // sales / orders
};

/** Last complete month against the same month a year before; null without a complete month. */
export function monthFigures(months: Month[]): MonthFigures | null {
  const complete = months.filter((month) => month.complete);
  const last = complete.at(-1);
  if (!last) return null;
  const [year, number] = last.month.split("-");
  const before = complete.find((month) => month.month === `${Number(year) - 1}-${number}`);

  function figure(of: (month: Month) => number): Figure {
    const value = of(last as Month);
    return { value, change: before && of(before) > 0 ? value / of(before) - 1 : null };
  }
  return {
    month: last.month,
    sales: figure((month) => month.revenue),
    orders: figure((month) => month.n_invoices),
    customers: figure((month) => month.n_customers),
    average: figure((month) => month.revenue / month.n_invoices),
  };
}

export type Slot = StatusName | "left";

/** The calls of the week as a loyalty card: one slot per call. Called, no answer, excluded, left. */
export function slots(week: Week, handled: HandledCustomer[]): Slot[] {
  const treated: Slot[] = handled.map((customer) => customer.status).sort(); // "called" first
  // Excluded customers count as done, but the API never lists them
  const excluded = Math.max(0, week.done - treated.length);
  return [
    ...treated,
    ...Array<Slot>(excluded).fill("do_not_contact"),
    ...Array<Slot>(week.left).fill("left"),
  ];
}

/** Rules as pairs of products: "A, then B" and "B, then A" are one pair, the best one kept. */
export function pairs(rules: Rule[], count: number): Rule[] {
  const best = new Map<string, Rule>();
  for (const rule of rules) {
    const key = [...rule.antecedent, rule.consequent].sort().join("+");
    const kept = best.get(key);
    if (!kept || rule.confidence > kept.confidence) best.set(key, rule);
  }
  return [...best.values()].slice(0, count);
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** Order days as places on a line: 0 = `days` before the data date, 1 = the data date. */
export function rhythm(orders: OrderDay[], asOf: string, days: number): number[] {
  const end = Date.parse(asOf);
  return orders
    .map((order) => 1 - (end - Date.parse(order.day)) / DAY_MS / days)
    .filter((place) => place >= 0);
}

const MONTH_NAMES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

export type SeasonRow = {
  label: string; // "Jan"
  now: number | null; // sales of a complete month of the last year
  partial: number | null; // sales of a month the data covers only in part
  before: number | null; // same month a year before
};

/** The last year of the data month by month, beside the year before. */
export function seasons(months: Month[]): { year: number; rows: SeasonRow[] } {
  const year = Math.max(...months.map((month) => Number(month.month.slice(0, 4))));
  const rows = MONTH_NAMES.map((label, i) => {
    const find = (y: number) =>
      months.find((month) => month.month === `${y}-${String(i + 1).padStart(2, "0")}`);
    const now = find(year);
    const before = find(year - 1);
    return {
      label,
      now: now?.complete ? now.revenue : null,
      partial: now && !now.complete ? now.revenue : null,
      before: before?.complete ? before.revenue : null,
    };
  });
  return { year, rows };
}
