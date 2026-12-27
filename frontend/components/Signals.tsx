// No hooks and no "use client": rendered on the server.
import Icon, { type IconName } from "@/components/Icon";
import Meter from "@/components/Meter";
import { formatPercent } from "@/lib/format";
import type { ModelReport } from "@/lib/types";

// The 7 facts of ml/repurchase.py, as questions a shopkeeper would ask
const FACTS: Record<string, { icon: IconName; label: string }> = {
  frequency: { icon: "repeat", label: "How many times did they order?" },
  recency: { icon: "clock", label: "How long ago was the last order?" },
  invoices_90d: { icon: "calendar", label: "Did they order in the last 90 days?" },
  monetary: { icon: "coin", label: "How much did they spend in all?" },
  tenure: { icon: "person", label: "How long have they been a customer?" },
  n_products: { icon: "box", label: "How many different products?" },
  avg_basket: { icon: "cart", label: "How big is a usual order?" },
};

/** What the score looks at, the most useful fact first. */
export default function Signals({ importances }: { importances: ModelReport["importances"] }) {
  return (
    <ul className="meter-list">
      {importances.map(({ feature, importance }) => (
        <li key={feature}>
          <span className="tile-icon tone-accent">
            <Icon name={FACTS[feature]?.icon ?? "list"} />
          </span>
          <div>
            <Meter share={importance} />
            {FACTS[feature]?.label ?? feature}
          </div>
          <strong>{formatPercent(importance, 0)}</strong>
        </li>
      ))}
    </ul>
  );
}
