import { formatCompactPounds, formatInt, formatMonth, formatPounds } from "@/lib/format";
import type { Figure, MonthFigures as Figures } from "@/lib/dashboard";

/** "3% more than Nov 2010": a sentence, so the direction never rests on a colour. */
function Change({ figure, before }: { figure: Figure; before: string }) {
  if (figure.change === null) return <dd className="note">No {before} to compare with</dd>;
  const percent = Math.round(Math.abs(figure.change) * 100);
  if (percent === 0) return <dd className="note">Same as {before}</dd>;
  const up = figure.change > 0;
  return (
    <dd className={up ? "change is-up" : "change is-down"}>
      {percent}% {up ? "more" : "less"} than {before}
    </dd>
  );
}

/** Last complete month in four figures, each against the same month a year before. */
export default function MonthFigures({ figures }: { figures: Figures }) {
  const [year, number] = figures.month.split("-");
  const before = formatMonth(`${Number(year) - 1}-${number}`);
  const cells: [string, string, Figure][] = [
    ["Sales", formatCompactPounds(figures.sales.value), figures.sales],
    ["Orders", formatInt(figures.orders.value), figures.orders],
    ["Customers who ordered", formatInt(figures.customers.value), figures.customers],
    ["Average order", formatPounds(figures.average.value), figures.average],
  ];
  return (
    <section aria-labelledby="month-title">
      <h2 id="month-title" className="month-title">
        {formatMonth(figures.month)}, the last full month
      </h2>
      <dl className="month-figures">
        {cells.map(([label, value, figure]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="month-value">{value}</dd>
            <Change figure={figure} before={before} />
          </div>
        ))}
      </dl>
    </section>
  );
}
