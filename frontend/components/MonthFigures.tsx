import { formatCompactPounds, formatInt, formatMonth, formatPounds } from "@/lib/format";
import type { Figure, MonthFigures as Figures } from "@/lib/dashboard";

/** "+3%": the sign says the direction, the colour only repeats it. */
function Change({ change }: { change: number | null }) {
  if (change === null) return null;
  const percent = Math.round(change * 100);
  if (percent === 0) return <span className="change">same</span>;
  return (
    <span className={percent > 0 ? "change is-up" : "change is-down"}>
      {percent > 0 ? "+" : "−"}
      {Math.abs(percent)}%
    </span>
  );
}

/** Last complete month beside the stamp card, each figure against the same month a year before. */
export default function MonthFigures({ figures }: { figures: Figures }) {
  const [year, number] = figures.month.split("-");
  const lines: [string, string, Figure][] = [
    ["Sales", formatCompactPounds(figures.sales.value), figures.sales],
    ["Orders", formatInt(figures.orders.value), figures.orders],
    ["Customers", formatInt(figures.customers.value), figures.customers],
    ["Average order", formatPounds(figures.average.value), figures.average],
  ];
  return (
    <div className="month">
      <h3>{formatMonth(figures.month)}</h3>
      <dl>
        {lines.map(([label, value, figure]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>
              {value} <Change change={figure.change} />
            </dd>
          </div>
        ))}
      </dl>
      <p className="note">Change since {formatMonth(`${Number(year) - 1}-${number}`)}</p>
    </div>
  );
}
