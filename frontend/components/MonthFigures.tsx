import { formatCompactPounds, formatInt, formatMonth, formatPounds } from "@/lib/format";
import type { Figure, MonthFigures as Figures } from "@/lib/dashboard";

/** "+3%": the sign says the direction, the colour only repeats it. */
function Change({ change }: { change: number | null }) {
  if (change === null) return <dd className="change">–</dd>;
  const percent = Math.round(change * 100);
  if (percent === 0) return <dd className="change">same</dd>;
  return (
    <dd className={percent > 0 ? "change is-up" : "change is-down"}>
      {percent > 0 ? "+" : "−"}
      {Math.abs(percent)}%
    </dd>
  );
}

/** Last complete month as a small ledger, each line against the same month a year before. */
export default function MonthFigures({ figures }: { figures: Figures }) {
  const [year, number] = figures.month.split("-");
  const lines: [string, string, Figure][] = [
    ["Sales", formatCompactPounds(figures.sales.value), figures.sales],
    ["Orders", formatInt(figures.orders.value), figures.orders],
    ["Customers", formatInt(figures.customers.value), figures.customers],
    ["Average order", formatPounds(figures.average.value), figures.average],
  ];
  return (
    <section className="panel month" aria-labelledby="month-title">
      <div className="month-head">
        <h2 id="month-title">{formatMonth(figures.month)}</h2>
        <p className="note">against {formatMonth(`${Number(year) - 1}-${number}`)}</p>
      </div>
      <dl className="month-lines">
        {lines.map(([label, value, figure]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="month-value">{value}</dd>
            <Change change={figure.change} />
          </div>
        ))}
      </dl>
    </section>
  );
}
