import RevenueChart from "@/components/RevenueChart";
import { formatInt, formatMonth, formatPounds } from "@/lib/format";
import { seasonalityInsight } from "@/lib/insights";
import type { Month } from "@/lib/types";

/** Sales per month: one sentence, the chart, and the numbers on demand. */
export default function SalesPanel({ months }: { months: Month[] }) {
  const partial = months.filter((month) => !month.complete);
  return (
    <section className="panel chart-panel" aria-labelledby="revenue-title">
      <h2 id="revenue-title">Sales per month</h2>
      <p className="lede-small">{seasonalityInsight(months)}</p>
      <RevenueChart months={months} />
      <p className="note">
        Cancelled orders are removed, partial returns are not subtracted.
        {partial.map((month) => (
          <span key={month.month}>
            {" "}
            {formatMonth(month.month)} is dashed: the data covers only part of it.
          </span>
        ))}
      </p>
      <details className="data-table">
        <summary>Show the numbers</summary>
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Sales, orders and customers per month</caption>
            <thead>
              <tr>
                <th scope="col">Month</th>
                <th scope="col" className="num">Sales</th>
                <th scope="col" className="num">Orders</th>
                <th scope="col" className="num">Known customers</th>
              </tr>
            </thead>
            <tbody>
              {months.map((month) => (
                <tr key={month.month}>
                  <th scope="row">
                    {formatMonth(month.month)}
                    {month.complete ? "" : " (partial)"}
                  </th>
                  <td className="num">{formatPounds(month.revenue)}</td>
                  <td className="num">{formatInt(month.n_invoices)}</td>
                  <td className="num">{formatInt(month.n_customers)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
