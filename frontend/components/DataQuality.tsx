// No hooks and no "use client": rendered on the server.
import { formatInt, formatPercent } from "@/lib/format";
import type { Quality } from "@/lib/types";

// One line per cleaning rule of the ETL
const RULES: Record<string, string> = {
  drop_missing_required: "Missing invoice, product, quantity, date or price",
  drop_exact_duplicates: "The same line twice",
  drop_cancelled_orders: "Cancelled orders, with the order they undo",
  drop_invalid_quantity_price: "Quantity or price zero or below",
  drop_non_products: "Postage, fees, vouchers and other non-products",
  drop_price_errors: "Price over 20 times the usual price",
};

/** All the rows of the shop as one bar, then a zoom on the few set aside and why. */
export default function DataQuality({ quality }: { quality: Quality }) {
  const removed = quality.raw_rows - quality.clean_rows;
  const kept = quality.clean_rows / quality.raw_rows;
  const reasons = Object.entries(quality.removed)
    .filter(([, rows]) => rows > 0)
    .sort(([, a], [, b]) => b - a);

  return (
    <div className="zoom">
      <p className="zoom-label">
        <span>
          <strong>{formatInt(quality.clean_rows)}</strong> rows used ({formatPercent(kept)})
        </span>
        <span>
          <strong>{formatInt(removed)}</strong> set aside
        </span>
      </p>
      <div className="zoom-bar" aria-hidden="true">
        <span style={{ width: `${kept * 100}%` }} />
        <span />
      </div>
      <svg className="zoom-beam" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
        <path d={`M${kept * 100} 0H100V10H0z`} />
      </svg>
      <div className="zoom-in">
        <h3>Why these rows were set aside</h3>
        <ul>
          {reasons.map(([rule, rows]) => (
            <li key={rule}>
              <span>{RULES[rule] ?? rule}</span>
              <strong>{formatInt(rows)}</strong>
              <span className="bar tone-coral" aria-hidden="true">
                <span style={{ width: `${(rows / reasons[0][1]) * 100}%` }} />
              </span>
            </li>
          ))}
        </ul>
        <p className="note">
          {formatInt(quality.clean_rows_without_customer)} of the rows used have no customer
          number. They count for the products sold together, never for a customer.
        </p>
      </div>
    </div>
  );
}
