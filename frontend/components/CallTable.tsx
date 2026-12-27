// No hooks and no "use client": rendered inside CallDesk (client).
import { formatDaysAgo, formatPounds, productName } from "@/lib/format";
import type { CallCustomer, StatusName } from "@/lib/types";

/** Most customers are in the United Kingdom: its short name keeps a row on two lines. */
function shortCountry(country: string): string {
  return country === "United Kingdom" ? "UK" : country;
}

/** Customers to call: why, what to talk about, what is at stake, and what was done. */
export default function CallTable({
  customers,
  caption,
  lost,
  openId,
  leaving,
  saving,
  onOpen,
  onRecord,
}: {
  customers: CallCustomer[];
  caption: string;
  lost: boolean; // lost customers have nothing at stake: show what they spent before
  openId: number | null;
  leaving: number | null;
  saving: boolean;
  onOpen: (id: number) => void;
  onRecord: (id: number, status: StatusName) => void;
}) {
  // The roles are repeated because the phone layout (display: grid) drops them in some browsers
  return (
    <table className="call-table" role="table">
      <caption className="visually-hidden">{caption}</caption>
      <thead role="rowgroup">
        <tr role="row">
          <th scope="col" role="columnheader">Customer</th>
          <th scope="col" role="columnheader">Why call</th>
          <th scope="col" role="columnheader">Ask about</th>
          <th scope="col" role="columnheader" className="num">
            {lost ? "Spent before" : "At stake"}
          </th>
          <th scope="col" role="columnheader">What happened</th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {customers.map((customer) => {
          const id = customer.customer_id;
          const classes = [id === openId && "is-selected", id === leaving && "is-leaving"];
          return (
            <tr key={id} role="row" className={classes.filter(Boolean).join(" ") || undefined}>
              <td role="cell" className="call-who">
                <button
                  type="button"
                  id={`open-${id}`}
                  className="row-open"
                  aria-expanded={id === openId}
                  aria-label={`Customer ${id}, open the card`}
                  onClick={() => onOpen(id)}
                >
                  {id}
                </button>
                <span className="call-sub">
                  <span className={`swatch seg-${customer.segment}`} aria-hidden="true" />
                  {customer.segment_name}, {shortCountry(customer.country)}
                </span>
              </td>
              <td role="cell" className="call-why">
                {customer.missed_orders > 1 && !lost ? (
                  <>
                    <strong>{customer.missed_orders} orders missed.</strong> {customer.reason}
                  </>
                ) : (
                  customer.reason
                )}
              </td>
              <td role="cell" className="call-ask">
                {customer.ask_about ? productName(customer.ask_about) : "Their last order"}
              </td>
              <td
                role="cell"
                className="num call-stake"
                title={`Last order ${formatDaysAgo(customer.recency)}`}
              >
                {formatPounds(lost ? customer.monetary_net : customer.stake)}
              </td>
              <td role="cell" className="call-actions">
                <button
                  type="button"
                  className="button-done"
                  disabled={saving}
                  aria-label={`Called ${id}`}
                  onClick={() => onRecord(id, "called")}
                >
                  Called
                </button>
                <button
                  type="button"
                  disabled={saving}
                  aria-label={`No answer from ${id}`}
                  onClick={() => onRecord(id, "no_answer")}
                >
                  No answer
                </button>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
