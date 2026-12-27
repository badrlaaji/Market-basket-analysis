// No hooks and no "use client": rendered inside CustomerPanel (client).
import {
  formatCount,
  formatDate,
  formatDaysAgo,
  formatInt,
  formatLift,
  formatPercent,
  formatPounds,
  productName,
} from "@/lib/format";
import type { CardProduct, CustomerCard, Offer, RiskLevel } from "@/lib/types";

const RISK_LABELS: Record<RiskLevel, string> = { high: "High", medium: "Medium", low: "Low" };
const LAST_ORDERS = 5;

/** "25 orders missed since 9 Mar 2011." (or the rhythm, or why there is none). */
function whyNow(card: CustomerCard): string {
  const last = `Last order ${formatDaysAgo(card.recency)}.`;
  const lastDay = card.orders.at(-1)?.day;
  if (card.missed_orders > 1 && lastDay) {
    return `${formatInt(card.missed_orders)} orders missed since ${formatDate(lastDay)}.`;
  }
  if (card.usual_gap_days === null) return `One order day so far, no usual rhythm yet. ${last}`;
  return `Usually orders every ${formatInt(Math.round(card.usual_gap_days))} days. ${last}`;
}

/** "Every ~12 days, last 30 days ago" (or "Bought once, 30 days ago"). */
function productRhythm(product: CardProduct): string {
  const last = formatDaysAgo(product.days_since);
  if (product.usual_gap_days === null) return `Bought once, ${last}`;
  return `Every ~${formatInt(Math.round(product.usual_gap_days))} days, last ${last}`;
}

/** One offer: the product and why (a buying pattern, or only a best seller). */
function OfferItem({ offer }: { offer: Offer }) {
  const pattern = offer.kind === "pattern";
  return (
    <li className={pattern ? "offer" : "offer is-fallback"}>
      <div>
        <p className="offer-name">{productName(offer.description)}</p>
        <p className="note">
          {pattern && offer.confidence !== null && offer.lift !== null
            ? `In ${formatPercent(offer.confidence, 0)} of the baskets with ${offer.because
                .map(productName)
                .join(" + ")}, ${formatLift(offer.lift)} more often than usual`
            : "Popular with all customers"}
        </p>
      </div>
      <span className={pattern ? "badge badge-pattern" : "badge"}>
        {pattern ? "Buying pattern" : "Best seller"}
      </span>
    </li>
  );
}

/** "Ask if they need “Tea towels” again": the first sentence of the call. */
function OpeningLine({ card }: { card: CustomerCard }) {
  const [product] = card.products;
  if (!product) return null;
  return (
    <div className="card-say">
      <h3>What to say first</h3>
      <p>
        Ask if they need “{productName(product.description)}” again. They bought it{" "}
        {product.n_orders === 1 ? "once" : `${formatInt(product.n_orders)} times`}, the last time{" "}
        {formatDaysAgo(product.days_since)}.
      </p>
    </div>
  );
}

/** Last order days, the most recent first: what the customer calls "my last order". */
function LastOrders({ card }: { card: CustomerCard }) {
  const last = card.orders.slice(-LAST_ORDERS).reverse();
  if (last.length === 0) return null;
  return (
    <div className="card-receipt">
      <h3>Last orders</h3>
      <dl>
        {last.map((order) => (
          <div key={order.day}>
            <dt>{formatDate(order.day)}</dt>
            <dd>{formatPounds(order.amount)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** The card: why call, what to say, the figures, the orders, the products. */
export default function CustomerCardBody({ card }: { card: CustomerCard }) {
  return (
    <>
      <p className="card-meta">
        <span className="chip">
          <span className={`swatch seg-${card.segment}`} aria-hidden="true" /> {card.segment_name}
        </span>{" "}
        {card.country}, customer since {formatDate(card.first_order)}
      </p>
      <p className="card-why">
        {whyNow(card)}{" "}
        {card.overdue && <span className="badge badge-alert">Overdue</span>}
      </p>
      {card.rough_rhythm && card.usual_gap_days !== null && (
        <p className="note">
          A rough guide: the rhythm comes from only {formatInt(card.n_order_days)} order days.
        </p>
      )}
      <OpeningLine card={card} />
      {card.reasons.length > 0 && (
        <>
          <h3>Why call them</h3>
          <ul className="card-reasons">
            {card.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </>
      )}

      <dl className="card-figures">
        <div>
          <dt>Risk of leaving</dt>
          <dd>{RISK_LABELS[card.risk_level]}</dd>
          <dd className="note">
            {formatPercent(card.proba_90d, 0)} chance of ordering within 90 days
          </dd>
        </div>
        <div>
          <dt>Spent (net)</dt>
          <dd>{formatPounds(card.monetary_net)}</dd>
          <dd className="note">
            {formatCount(card.n_orders, "order")}, {formatPounds(card.average_order)} each;{" "}
            {formatPounds(card.spend_12m)} in the last 12 months
          </dd>
        </div>
        <div className="is-stake">
          <dt>Money at stake</dt>
          <dd>{formatPounds(card.stake)}</dd>
        </div>
      </dl>

      <LastOrders card={card} />

      <h3>What they usually buy</h3>
      <ol className="card-list">
        {card.products.map((product) => (
          <li key={product.stock_code}>
            <span>
              {productName(product.description)}{" "}
              {product.due && <span className="badge badge-alert">Due for reorder</span>}
            </span>
            <span className="code">
              {formatCount(product.n_orders, "order")}. {productRhythm(product)}
            </span>
          </li>
        ))}
      </ol>

      {card.lost_products.length > 0 && (
        <>
          <h3>No longer bought</h3>
          <ul className="card-list">
            {card.lost_products.map((product) => (
              <li key={product.stock_code}>
                <span>{productName(product.description)}</span>
                <span className="code">
                  {formatCount(product.n_orders, "order")}, about every{" "}
                  {formatInt(Math.round(product.usual_gap_days))} days, none for{" "}
                  {formatInt(product.days_since)} days
                </span>
              </li>
            ))}
          </ul>
          <p className="note">They kept ordering, but not these: worth asking why.</p>
        </>
      )}

      <h3>What to offer</h3>
      <ul className="offers">
        {card.offers.map((offer) => (
          <OfferItem key={offer.stock_code} offer={offer} />
        ))}
      </ul>
    </>
  );
}
