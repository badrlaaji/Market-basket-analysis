import Link from "next/link";
import { formatPercent, productName } from "@/lib/format";
import type { Rule } from "@/lib/types";

/** Products to put side by side or to suggest at the till, in plain words. */
export default function PairList({ rules }: { rules: Rule[] }) {
  return (
    <section className="panel side-panel" aria-labelledby="pairs-title">
      <h2 id="pairs-title">Sell these together</h2>
      <ul className="pair-list">
        {rules.map((rule) => (
          <li key={`${rule.antecedent}-${rule.consequent}`}>
            <p>
              <strong>{rule.antecedent_names.map(productName).join(" + ")}</strong>
              <br />
              with <strong>{productName(rule.consequent_name)}</strong>
            </p>
            <p className="note">
              {formatPercent(rule.confidence, 0)} of the orders with the first have the second.
            </p>
          </li>
        ))}
      </ul>
      <Link href="/basket">Find what goes with a product</Link>
    </section>
  );
}
