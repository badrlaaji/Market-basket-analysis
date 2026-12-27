import Link from "next/link";
import { connection } from "next/server";
import { fetchApi } from "@/lib/fastapi";
import { formatCount, formatDate, formatInt, formatPercent, formatPounds } from "@/lib/format";
import type { FollowUp, Outcome, Run } from "@/lib/types";

const RUNS_SHOWN = 5;

/** "40%", or a dash when nobody is in the group yet. */
function share(outcome: Outcome): string {
  return outcome.customers === 0 ? "–" : formatPercent(outcome.ordered / outcome.customers, 0);
}

/** The answer in one sentence, with no promise the figures do not support. */
function answer({ called, not_called, clear, waiting, window_days }: FollowUp): string {
  if (called.customers === 0) {
    return waiting === 0
      ? "No call recorded yet. Say what happened after each call and this page fills up."
      : `${formatCount(waiting, "customer")} called. The answer comes ${window_days} days after each call.`;
  }
  const figures =
    `${share(called)} of the customers you called ordered within ${window_days} days, ` +
    `against ${share(not_called)} of the next ones on the list. `;
  if (!clear) return `${figures}The difference can still be luck.`;
  const better = called.ordered / called.customers > not_called.ordered / not_called.customers;
  return `${figures}${better ? "That is more than luck." : "The calls did not bring more orders."}`;
}

export default async function ResultsPage() {
  await connection(); // render at request time: no FastAPI call during next build
  const [report, runs] = await Promise.all([
    fetchApi<FollowUp>("/follow-up"),
    fetchApi<Run[]>("/runs"),
  ]);
  const groups: [string, Outcome][] = [
    ["Customers you called", report.called],
    ["Next on the list, not called", report.not_called],
  ];

  return (
    <main className="dashboard">
      <h1>Results</h1>
      <section className="panel" aria-labelledby="calls-worked">
        <h2 id="calls-worked">Did the calls work?</h2>
        <p className="result-answer">{answer(report)}</p>
        {report.called.customers === 0 ? (
          <p>
            <Link className="button button-primary" href="/win-back">
              Open the call list
            </Link>
          </p>
        ) : (
          <>
            <div className="scroll-x">
              <table>
                <caption className="visually-hidden">Orders after the calls</caption>
                <thead>
                  <tr>
                    <th scope="col">Group</th>
                    <th scope="col" className="num">Customers</th>
                    <th scope="col" className="num">Ordered</th>
                    <th scope="col" className="num">Share</th>
                    <th scope="col" className="num">Sales</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map(([label, outcome]) => (
                    <tr key={label}>
                      <th scope="row">{label}</th>
                      <td className="num">{formatInt(outcome.customers)}</td>
                      <td className="num">{formatInt(outcome.ordered)}</td>
                      <td className="num strong">{share(outcome)}</td>
                      <td className="num">{formatPounds(outcome.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="note">
              A comparison, not a proof: you choose who to call, so the two groups are never quite
              the same.
              {report.waiting > 0 &&
                ` ${formatCount(report.waiting, "customer")} called more recently still have time to order.`}
            </p>
          </>
        )}
      </section>

      {report.customers.length > 0 && (
        <section className="panel" aria-labelledby="came-back">
          <h2 id="came-back">Who ordered after your call</h2>
          <div className="scroll-x">
            <table>
              <thead>
                <tr>
                  <th scope="col">Customer</th>
                  <th scope="col">Called</th>
                  <th scope="col">Ordered</th>
                  <th scope="col" className="num">Orders in {report.window_days} days</th>
                </tr>
              </thead>
              <tbody>
                {report.customers.map((customer) => (
                  <tr key={customer.customer_id}>
                    <th scope="row">
                      <Link href={`/win-back?customer=${customer.customer_id}`}>
                        {customer.customer_id}
                      </Link>
                    </th>
                    <td>{formatDate(customer.called_on)}</td>
                    <td>{formatDate(customer.ordered_on)}</td>
                    <td className="num">{formatPounds(customer.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="panel" aria-labelledby="updates">
        <h2 id="updates">Data updates</h2>
        <p className="lede-small">
          Each update reads the sales of the shop and prepares the lists again. If one fails, the
          app keeps the last good results.
        </p>
        <ul className="run-list">
          {runs.slice(0, RUNS_SHOWN).map((run) => (
            <li key={run.finished_at}>
              <span>{formatDate(run.finished_at.slice(0, 10))}</span>
              <span className={run.status === "ok" ? "badge badge-pattern" : "badge badge-alert"}>
                {run.status === "ok" ? "Done" : "Failed"}
              </span>
              <span className="note">
                {run.status === "ok" && run.as_of
                  ? `Lists prepared for ${formatDate(run.as_of)}`
                  : "The previous results are still shown"}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
