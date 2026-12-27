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
              {rule.antecedent_names.map(productName).join(" + ")}
              <span className="pair-plus">
                <span aria-hidden="true">+ </span>
                <span className="visually-hidden">with </span>
                {productName(rule.consequent_name)}
              </span>
            </p>
            <p className="pair-share">
              <strong>{formatPercent(rule.confidence, 0)}</strong>
              <span>take both</span>
            </p>
          </li>
        ))}
      </ul>
      <p className="note">Of the orders with the first product, the share that also has the second.</p>
      <Link href="/basket">Find what goes with a product</Link>
    </section>
  );
}
