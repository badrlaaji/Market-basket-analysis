"use client"; // the slider, the group and the order update the answer, the list and the address

import { useEffect, useState } from "react";
import AnalystDetails from "@/components/AnalystDetails";
import CampaignEstimate from "@/components/CampaignEstimate";
import CustomerPanel from "@/components/CustomerPanel";
import NextStep from "@/components/NextStep";
import ProbaHistogram from "@/components/ProbaHistogram";
import Term from "@/components/Term";
import {
  formatCompactPounds,
  formatDaysAgo,
  formatInt,
  formatPercent,
  formatPounds,
} from "@/lib/format";
import {
  THRESHOLD_MAX,
  THRESHOLD_MIN,
  THRESHOLD_STEP,
  atRiskExportQuery,
  WEEKLY_CALLS,
  atRiskQuery,
  segmentQuery,
  winBackSearch,
  type WinBackState,
} from "@/lib/queries";
import type {
  AtRiskPage,
  AtRiskSort,
  CallGroup,
  HistogramBin,
  SegmentProfile,
} from "@/lib/types";
import { useCustomerCard } from "@/lib/useCustomerCard";
import { useDebounce } from "@/lib/useDebounce";

type Shown = { query: string; page: AtRiskPage };
type Bins = { query: string; bins: HistogramBin[] };

const FOLDED_ROWS = 10; // rows shown before "Show all"
const SORT_LABELS: Record<AtRiskSort, string> = {
  stake: "Money at stake",
  spend: "Highest spend",
};
// Three lists, three different actions
const LISTS: Record<CallGroup, { label: string; who: string; action: string }> = {
  now: {
    label: "Call now",
    who: "ordered within the year but may stop buying",
    action: `Call the ${WEEKLY_CALLS} at the top of the list this week, with a personal offer: they have the most money at stake. The next ${WEEKLY_CALLS} next week.`,
  },
  lost: {
    label: "Lost",
    who: "have not ordered for over a year",
    action:
      "Too late for a call each: send one reactivation offer to the whole list, then move on.",
  },
  one_order: {
    label: "One order only",
    who: "ordered once, over 90 days ago, and never came back",
    action: "Offer a small discount on a second order: they never got the habit.",
  },
};

/** GET a JSON route of Next.js; throws on an error status. */
async function getJson<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`status ${response.status}`);
  return response.json() as Promise<T>;
}

/** Live answer, filters kept in the address, customers to call first, histogram for analysts. */
export default function WinBackList({
  initialState,
  initialPage,
  initialBins,
  profiles,
}: {
  initialState: WinBackState;
  initialPage: AtRiskPage;
  initialBins: HistogramBin[];
  profiles: SegmentProfile[];
}) {
  const [threshold, setThreshold] = useState(initialState.threshold);
  const [segment, setSegment] = useState(initialState.segment);
  const [sort, setSort] = useState(initialState.sort);
  const [group, setGroup] = useState(initialState.group);
  const [shown, setShown] = useState<Shown>({
    query: atRiskQuery(
      initialState.threshold,
      initialState.segment,
      initialState.sort,
      initialState.group,
    ),
    page: initialPage,
  });
  const [histogram, setHistogram] = useState<Bins>({
    query: segmentQuery(initialState.segment),
    bins: initialBins,
  });
  const [error, setError] = useState("");
  const [unfolded, setUnfolded] = useState(false);
  const [openId, setOpenId] = useState(initialState.customer);

  const state: WinBackState = { threshold, segment, sort, group, customer: openId };
  const liveQuery = atRiskQuery(threshold, segment, sort, group);
  const query = useDebounce(liveQuery);
  const binsQuery = segmentQuery(segment);
  const loading = query !== shown.query || query !== liveQuery;
  const search = winBackSearch(state);

  // The address keeps the filters: a shared link or Back gives the same list.
  // replaceState, not the router: no new history entry, no server round trip.
  useEffect(() => {
    if (window.location.search !== search) {
      window.history.replaceState(null, "", `${window.location.pathname}${search}`);
    }
  }, [search]);

  useEffect(() => {
    if (query === shown.query) return; // the list already shows these filters
    const controller = new AbortController();
    getJson<AtRiskPage>(`/api/at-risk${query}`, controller.signal)
      .then((page) => {
        setShown({ query, page });
        setError("");
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(`Could not load the customers (${err instanceof Error ? err.message : err}).`);
      });
    return () => controller.abort();
  }, [query, shown.query]);

  useEffect(() => {
    if (binsQuery === histogram.query) return; // same segment: same histogram
    const controller = new AbortController();
    getJson<HistogramBin[]>(`/api/at-risk/histogram${binsQuery}`, controller.signal)
      .then((bins) => setHistogram({ query: binsQuery, bins }))
      .catch(() => {
        if (!controller.signal.aborted) setError("Could not load the histogram.");
      });
    return () => controller.abort();
  }, [binsQuery, histogram.query]);

  const { total, revenue_at_risk: revenue, customers, groups } = shown.page;
  const list = LISTS[group];
  const segmentName = profiles.find((p) => p.segment === segment)?.segment_name;
  const who = segmentName ? `${segmentName} customers` : "customers";
  const rows = unfolded ? customers : customers.slice(0, FOLDED_ROWS);
  // Lost customers all have 0 at stake: they are ranked by what they spent before
  const order =
    sort === "stake" && group !== "lost" ? "with the most money at stake" : "who spent the most";

  // Previous / Next walk the loaded list (a card opened from a link may not be in it)
  const openIndex = customers.findIndex((c) => c.customer_id === openId);
  const previousId = openIndex > 0 ? customers[openIndex - 1].customer_id : null;
  const nextId =
    openIndex >= 0 && openIndex < customers.length - 1
      ? customers[openIndex + 1].customer_id
      : null;
  const { card, error: cardError } = useCustomerCard(openId, nextId);

  function openCustomer(id: number) {
    setOpenId(id);
    const index = customers.findIndex((c) => c.customer_id === id);
    if (index >= FOLDED_ROWS) setUnfolded(true); // keep the open row visible
  }

  /** Close the card and give the focus back to the row (or phone card) it came from. */
  function closeCustomer() {
    const id = openId;
    setOpenId(null);
    requestAnimationFrame(() => {
      const openers = [`open-${id}`, `card-open-${id}`].map((x) => document.getElementById(x));
      openers.find((element) => element?.offsetParent)?.focus(); // the visible one
    });
  }

  return (
    <div className={openId === null ? "win-back-layout" : "win-back-layout has-panel"}>
      <div className="win-back-main">
        <header className="page-head">
          <h1 className="question">Who is about to stop buying?</h1>
          <p className={loading ? "answer is-loading" : "answer"} aria-live="polite">
            {formatInt(total)} {who} {list.who}. Together they spent{" "}
            {formatCompactPounds(revenue)}.
          </p>
          <p className="lede">
            They have less than a {formatPercent(threshold, 0)} chance of ordering in the 90 days
            after the date of the data. Choose who to contact first, then download the list for
            the team.
          </p>
        </header>

        <fieldset className="list-choice">
          <legend className="visually-hidden">Which list</legend>
          {(Object.keys(LISTS) as CallGroup[]).map((key) => (
            <label key={key} className={key === group ? "is-checked" : undefined}>
              <input
                type="radio"
                name="group"
                value={key}
                checked={key === group}
                onChange={() => {
                  setGroup(key);
                  setUnfolded(false);
                }}
              />
              {LISTS[key].label} <span className="count">{formatInt(groups[key])}</span>
            </label>
          ))}
        </fieldset>

        <NextStep>{list.action}</NextStep>

        <div className="controls">
          <label className="field">
            <span className="field-label">
              <span>
                <Term id="probability">Chance of ordering again</Term>, below
              </span>
              <output>{formatPercent(threshold, 0)}</output>
            </span>
            <input
              type="range"
              name="threshold"
              min={THRESHOLD_MIN}
              max={THRESHOLD_MAX}
              step={THRESHOLD_STEP}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
          </label>
          <label className="field">
            Customer group
            <select
              name="segment"
              value={segment ?? ""}
              onChange={(e) => setSegment(e.target.value === "" ? null : Number(e.target.value))}
            >
              <option value="">All groups</option>
              {profiles.map((p) => (
                <option key={p.segment} value={p.segment}>
                  {p.segment_name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Contact first
            <select name="sort" value={sort} onChange={(e) => setSort(e.target.value as AtRiskSort)}>
              {(Object.keys(SORT_LABELS) as AtRiskSort[]).map((key) => (
                <option key={key} value={key}>
                  {SORT_LABELS[key]}
                </option>
              ))}
            </select>
          </label>
          <a className="button" href={`/api/at-risk/export${atRiskExportQuery(state)}`} download>
            <span aria-hidden="true">↓</span> Download the list (CSV)
          </a>
          {group === "now" && (
            <a
              className="button"
              href={`/api/at-risk/export${atRiskExportQuery(state, WEEKLY_CALLS)}`}
              download
            >
              <span aria-hidden="true">↓</span> This week&apos;s {WEEKLY_CALLS} calls (CSV)
            </a>
          )}
        </div>
        {error && (
          <p className="error-text" role="alert">
            {error}
          </p>
        )}

        <CampaignEstimate page={shown.page} />

        <section aria-labelledby="list-title">
          <div className="section-head">
            <h2 id="list-title">Who to contact first</h2>
            <p className="note">
              <Term id="stake">Money at stake</Term> = spent in the last 12 months × chance of not
              coming back
            </p>
          </div>
          <p className="note list-status">
            The {formatInt(rows.length)} {order}
            {total > customers.length ? `, of ${formatInt(total)}` : ""}
            {loading ? ", updating…" : "."}
          </p>
          <div className={loading ? "is-loading" : undefined}>
            {customers.length > 0 ? (
              <div className="table-wrap">
                <table className="win-back-table">
                  <caption className="visually-hidden">
                    Customers to win back, {SORT_LABELS[sort].toLowerCase()} first
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Customer</th>
                      <th scope="col">Group</th>
                      <th scope="col">Chance of ordering</th>
                      <th scope="col">Last order</th>
                      <th
                        scope="col"
                        className="num"
                        aria-sort={sort === "stake" ? "descending" : undefined}
                      >
                        Money at stake
                      </th>
                      <th
                        scope="col"
                        className="num"
                        aria-sort={sort === "spend" ? "descending" : undefined}
                        title="Purchases minus cancelled products"
                      >
                        Spent (net)
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((customer) => (
                      <tr
                        key={customer.customer_id}
                        className={customer.customer_id === openId ? "is-selected" : undefined}
                        onClick={() => openCustomer(customer.customer_id)}
                      >
                        <td className="num-id">
                          <button
                            type="button"
                            id={`open-${customer.customer_id}`}
                            className="row-open"
                            aria-current={customer.customer_id === openId ? "true" : undefined}
                            aria-label={`Open the card of customer ${customer.customer_id}`}
                          >
                            {customer.customer_id}
                          </button>
                        </td>
                        <td>
                          <span
                            className={`swatch seg-${customer.segment}`}
                            aria-hidden="true"
                          />{" "}
                          {customer.segment_name}
                        </td>
                        <td>
                          <div className="cell-meter">
                            <span>{formatPercent(customer.proba_90d, 0)}</span>
                            <div className="meter" aria-hidden="true">
                              <span style={{ width: `${customer.proba_90d * 100}%` }} />
                            </div>
                          </div>
                        </td>
                        <td>{formatDaysAgo(customer.recency)}</td>
                        <td className={customer.stake < 0 ? "num loss" : "num strong"}>
                          {formatPounds(customer.stake)}
                        </td>
                        <td className={customer.monetary_net < 0 ? "num loss" : "num"}>
                          {formatPounds(customer.monetary_net)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {customers.length > 0 ? (
              <ul className="customer-cards" aria-label="Customers to win back">
                {rows.map((customer) => (
                  <li key={customer.customer_id}>
                    <button
                      type="button"
                      id={`card-open-${customer.customer_id}`}
                      aria-current={customer.customer_id === openId ? "true" : undefined}
                      onClick={() => openCustomer(customer.customer_id)}
                    >
                      <span className="cc-id num-id">{customer.customer_id}</span>
                      <span className="cc-stake">{formatPounds(customer.stake)}</span>
                      <span className="cc-meta">
                        {customer.segment_name} · {formatPercent(customer.proba_90d, 0)} chance
                      </span>
                      <span className="cc-label">at stake</span>
                      <span className="cc-last">Last order {formatDaysAgo(customer.recency)}</span>
                      <span className="cc-chevron" aria-hidden="true">
                        ›
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="empty">
                <p>No customer with these filters. Move the slider to the right to widen it.</p>
                {segment !== null && (
                  <p className="more">
                    <button type="button" onClick={() => setSegment(null)}>
                      Show every group
                    </button>
                  </p>
                )}
              </div>
            )}
          </div>
          {!unfolded && customers.length > FOLDED_ROWS && (
            <p className="more">
              <button type="button" onClick={() => setUnfolded(true)}>
                Show all {formatInt(customers.length)} customers
              </button>
            </p>
          )}
        </section>

        <AnalystDetails>
          <h3 className="tab-title">
            How likely each {segmentName ? `${segmentName} customer` : "customer"} is to order
            again
          </h3>
          <div className={histogram.query === binsQuery ? undefined : "is-loading"}>
            <ProbaHistogram bins={histogram.bins} threshold={threshold} />
          </div>
          <p className="note">
            Customers per band of 5 points of <Term id="probability">chance</Term>. The coloured
            bars, left of the line, are the customers counted above. The chances run low in this
            season, so read them as a ranking.
          </p>
        </AnalystDetails>
      </div>
      {openId !== null && (
        <CustomerPanel
          customerId={openId}
          card={card}
          error={cardError}
          onClose={closeCustomer}
          onPrevious={previousId === null ? null : () => openCustomer(previousId)}
          onNext={nextId === null ? null : () => openCustomer(nextId)}
        />
      )}
    </div>
  );
}
