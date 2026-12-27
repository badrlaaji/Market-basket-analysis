// No hooks and no "use client": rendered on the server.
import { formatDate } from "@/lib/format";
import type { ModelMetrics } from "@/lib/types";

const DAY_MS = 24 * 60 * 60 * 1000;

/** How the score was checked: the orders it could read, then the 90 days kept hidden. */
export default function CheckTimeline({ firstDate, m }: { firstDate: string; m: ModelMetrics }) {
  const known = (Date.parse(m.test_date) - Date.parse(firstDate)) / DAY_MS;
  return (
    <figure className="check-line">
      <div className="check-bar" style={{ gridTemplateColumns: `${known}fr ${m.horizon_days}fr` }}>
        <span className="check-known">Orders the score could read</span>
        <span className="check-hidden">
          <span className="visually-hidden">Orders kept hidden</span>
        </span>
      </div>
      <figcaption>
        <span>{formatDate(firstDate)}</span>
        <span>
          <strong>{formatDate(m.test_date)}</strong>, the score makes its guess
          <br />
          the next {m.horizon_days} days are hidden from it
        </span>
      </figcaption>
    </figure>
  );
}
