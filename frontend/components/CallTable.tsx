// No hooks and no "use client": rendered inside CallDesk (client).
import type { MouseEvent } from "react";
import Icon from "@/components/Icon";
import RhythmStrip from "@/components/RhythmStrip";
import { formatInt, formatPounds, productName } from "@/lib/format";
import type { CallCustomer, StatusName } from "@/lib/types";

/** Most customers are in the United Kingdom: its short name keeps the line short. */
function shortCountry(country: string): string {
  return country === "United Kingdom" ? "UK" : country;
}

/** Why call, in two lines: how long the silence is, and what was usual. */
function Silence({ customer }: { customer: CallCustomer }) {
  const { recency, usual_gap_days: gap, missed_orders: missed } = customer;
  if (gap === null) {
    return (
      <>
        <strong>Ordered once</strong>
        <span className="call-sub">{formatInt(recency)} days ago</span>
      </>
    );
  }
  return (
    <>
      <strong>{formatInt(recency)} days silent</strong>
      <span className="call-sub">
        Usually every {formatInt(Math.round(gap))} days
        {missed > 1 && `, ${formatInt(missed)} missed`}
      </span>
    </>
  );
}

/** Customers to call: why, what to talk about, what is at stake, and what was done. */
export default function CallTable({
  customers,
  asOf,
  caption,
  lost,
  openId,
  leaving,
  saving,
  onOpen,
  onRecord,
}: {
  customers: CallCustomer[];
  asOf: string; // date of the data: the silence is counted up to it
  caption: string;
  lost: boolean; // lost customers have nothing at stake: show what they spent before
  openId: number | null;
  leaving: number | null;
  saving: boolean;
  onOpen: (id: number) => void;
  onRecord: (id: number, status: StatusName) => void;
}) {
  /** The whole row opens the card with a mouse; the number is the button for the keyboard. */
  function onRowClick(event: MouseEvent<HTMLTableRowElement>, id: number) {
    if (!(event.target as HTMLElement).closest("button")) onOpen(id);
  }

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
          <th scope="col" role="columnheader">
            <span className="visually-hidden">What happened</span>
          </th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        {customers.map((customer) => {
          const id = customer.customer_id;
          const classes = [id === openId && "is-selected", id === leaving && "is-leaving"];
          return (
            <tr
              key={id}
              role="row"
              className={classes.filter(Boolean).join(" ") || undefined}
              style={{ viewTransitionName: `call-${id}` }}
              onClick={(event) => onRowClick(event, id)}
            >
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
                <Silence customer={customer} />
                <RhythmStrip orders={customer.orders} asOf={asOf} />
              </td>
              <td role="cell" className="call-ask">
                {customer.ask_about ? productName(customer.ask_about) : "Their last order"}
              </td>
              <td role="cell" className="num call-stake">
                {formatPounds(lost ? customer.monetary_net : customer.stake)}
              </td>
              <td role="cell" className="call-actions">
                <div>
                  <button
                    type="button"
                    className="button-done"
                    disabled={saving}
                    aria-label={`Called ${id}`}
                    onClick={() => onRecord(id, "called")}
                  >
                    <Icon name="check" /> Called
                  </button>
                  <button
                    type="button"
                    className="button-missed"
                    disabled={saving}
                    aria-label={`No answer from ${id}`}
                    onClick={() => onRecord(id, "no_answer")}
                  >
                    <Icon name="missed" /> No answer
                  </button>
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
