import { formatInt, formatPercent } from "@/lib/format";
import type { Quality } from "@/lib/types";

// One line per cleaning rule of the ETL, in the order they run
const RULES: Record<string, string> = {
  drop_missing_required: "Missing invoice, product, quantity, date or price",
  drop_exact_duplicates: "Same line twice",
  drop_cancelled_orders: "Cancelled orders (the cancellation and the order it undoes)",
  drop_invalid_quantity_price: "Quantity or price zero or below",
  drop_non_products: "Postage, fees, vouchers and other non-products",
  drop_price_errors: "Price over 20 times the usual price of the product",
};

/** What happened to the shop's rows before any number was computed. */
export default function DataQuality({ quality }: { quality: Quality | null }) {
  if (!quality) return null; // outputs written before the report existed
  const removed = quality.raw_rows - quality.clean_rows;

  return (
    <section className="section" aria-labelledby="data-quality">
      <div className="section-head">
        <h2 id="data-quality">What happened to the data</h2>
        <p className="note">
          {formatPercent(removed / quality.raw_rows)} of the rows were set aside, each for a
          reason below.
        </p>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Step</th>
              <th scope="col" className="num">
                Rows
              </th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Rows read from the source</td>
              <td className="num">{formatInt(quality.raw_rows)}</td>
            </tr>
            {Object.entries(quality.removed).map(([rule, rows]) => (
              <tr key={rule}>
                <td>{RULES[rule] ?? rule}</td>
                <td className="num">−{formatInt(rows)}</td>
              </tr>
            ))}
            <tr>
              <td className="strong">Rows used</td>
              <td className="num strong">{formatInt(quality.clean_rows)}</td>
            </tr>
            <tr>
              <td>… of which without a customer number (baskets only)</td>
              <td className="num">{formatInt(quality.clean_rows_without_customer)}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
