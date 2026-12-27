"use client"; // records the actions, opens the customer card, keeps the filters in the address

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import CallFilters from "@/components/CallFilters";
import CallTable from "@/components/CallTable";
import CustomerPanel from "@/components/CustomerPanel";
import StampCard from "@/components/StampCard";
import { callsQuery, callsSearch, PAGE_SIZE, type CallState, type ListTab } from "@/lib/calls";
import { formatCount, formatInt, formatPounds } from "@/lib/format";
import type { CallPage, SegmentProfile, StatusName } from "@/lib/types";
import { useCalls } from "@/lib/useCalls";
import { useCustomerCard } from "@/lib/useCustomerCard";

const HOME_ROWS = 6; // the home shows the top of the week, the rest is one click away
const TOAST_MS = 8000;

const SAVED: Record<StatusName, string> = {
  called: "marked as called",
  no_answer: "will come back in 7 days",
  do_not_contact: "will not be listed again",
  to_call: "is back on the list",
};
const LIST_TITLES: Record<ListTab, string> = {
  week: "Calls of this week",
  call: "All to call",
  lost: "Lost customers",
  one_order: "One order only",
};
// What to do with the lists that are not worth a call each
const ADVICE: Partial<Record<ListTab, string>> = {
  lost: "No order for over a year. One offer sent to the whole list costs less than a call each.",
  one_order: "One order, 90 days ago or more. A small discount can start the habit.",
};

/** The call list and, beside it, the open customer card (or the children: the home widgets). */
export default function CallDesk({
  home = false,
  initialState,
  initialPage,
  profiles,
  summary,
  children,
}: {
  home?: boolean;
  initialState: CallState;
  initialPage: CallPage;
  profiles: SegmentProfile[];
  summary?: ReactNode; // home: the figures of the month, beside the stamps
  children?: ReactNode;
}) {
  const [state, setState] = useState(initialState);
  const [limit, setLimit] = useState(PAGE_SIZE);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ id: number; status: StatusName } | null>(null);
  const { page, loading, leaving, error, record } = useCalls(
    initialPage,
    callsQuery(state, limit),
  );

  const openId = state.customer;
  const rows = home ? page.customers.slice(0, HOME_ROWS) : page.customers;
  const place = page.customers.findIndex((c) => c.customer_id === openId);
  const previousId = page.customers[place - 1]?.customer_id ?? null;
  const nextId = place < 0 ? null : (page.customers[place + 1]?.customer_id ?? null);
  const { card, error: cardError, update } = useCustomerCard(openId, nextId);
  const total = state.list === "week" ? page.customers.length : page.total;

  // The calls of the week are all loaded, unless a group is chosen or another list is open
  const wholeWeek = state.list === "week" && state.segment === null;
  const weekStake = wholeWeek ? page.customers.reduce((sum, c) => sum + c.stake, 0) : null;
  const firstId = page.customers[0]?.customer_id ?? null;

  // The address keeps the filters: a shared link or Back gives the same list
  const search = callsSearch(state);
  useEffect(() => {
    if (window.location.search !== search) {
      window.history.replaceState(null, "", `${window.location.pathname}${search}`);
    }
  }, [search]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), TOAST_MS);
    return () => clearTimeout(timer);
  }, [toast]);

  function open(id: number | null) {
    setState((current) => ({ ...current, customer: id }));
  }

  /** Close the card and give the focus back to the row it came from. */
  function close() {
    const id = openId;
    open(null);
    requestAnimationFrame(() => document.getElementById(`open-${id}`)?.focus());
  }

  async function save(id: number, status: StatusName) {
    setSaving(true);
    const saved = await record(id, status);
    setSaving(false);
    if (!saved) return;
    update(id, { status, as_of: page.as_of });
    setToast({ id, status });
    // From the card: straight to the next customer of the list
    if (id === openId && status !== "to_call" && nextId !== null) open(nextId);
  }

  // Said on the page and, on a phone, inside the open card: the card covers the page
  const notice = (
    <div className="toast-zone" role="status">
      {toast && (
        <p className="toast" key={`${toast.id}-${toast.status}`}>
          <span>
            Customer {toast.id} {SAVED[toast.status]}.
          </span>
          {toast.status !== "to_call" && (
            <button type="button" disabled={saving} onClick={() => save(toast.id, "to_call")}>
              Undo
            </button>
          )}
        </p>
      )}
    </div>
  );

  const advice =
    state.list === "call"
      ? `${formatPounds(page.stake)} a year at stake with ${formatCount(page.total, "customer")}.`
      : ADVICE[state.list];

  const stamps = (
    <StampCard
      week={page.week}
      handled={page.handled}
      stake={weekStake}
      onStart={firstId === null ? null : () => open(firstId)}
    >
      {summary}
    </StampCard>
  );

  return (
    <>
      {!home && stamps}
      <div className={home || openId !== null ? "desk has-side" : "desk"}>
        <div className="desk-left">
        {home && stamps}
        <section className="desk-main panel" aria-labelledby="calls-title">
          {home ? (
            <div className="desk-head">
              <h2 id="calls-title">Who to call first</h2>
              <p className="note">
                Most money at stake first. In the drawing, a line is an order of the last two years,
                red is the silence since.
              </p>
            </div>
          ) : (
            <>
              <h2 id="calls-title" className="visually-hidden">
                {LIST_TITLES[state.list]}
              </h2>
              <CallFilters
                state={state}
                page={page}
                profiles={profiles}
                onChange={(change) => {
                  setState((current) => ({ ...current, ...change }));
                  setLimit(PAGE_SIZE);
                }}
              />
              {advice && <p className="desk-advice">{advice}</p>}
            </>
          )}
        {error && (
          <p className="error-text desk-error" role="alert">
            {error}
          </p>
        )}

        <div className={loading ? "is-loading" : undefined} aria-busy={loading}>
          {rows.length > 0 ? (
            <CallTable
              customers={rows}
              asOf={page.as_of}
              caption={`${LIST_TITLES[state.list]}, ${formatInt(rows.length)} shown`}
              lost={state.list === "lost"}
              openId={openId}
              leaving={leaving}
              saving={saving}
              onOpen={(id) => open(id === openId ? null : id)}
              onRecord={save}
            />
          ) : (
            <div className="desk-empty">
              {state.list === "week" && page.week.left === 0 ? (
                <>
                  <h3>This week’s calls are done</h3>
                  <p>The next 25 arrive with the next sales. You can also go further down the list.</p>
                </>
              ) : (
                <>
                  <h3>Nobody on this list</h3>
                  <p>Choose another list or another group.</p>
                </>
              )}
            </div>
          )}
        </div>

        {(home || rows.length < total) && (
          <div className="desk-foot">
            {home ? (
              <Link href="/win-back" className="button">
                {rows.length < total
                  ? `See the ${formatInt(total)} calls of the week`
                  : "Open the call list"}
              </Link>
            ) : (
              <button type="button" onClick={() => setLimit(limit + PAGE_SIZE)}>
                Show {formatInt(Math.min(PAGE_SIZE, total - rows.length))} more of{" "}
                {formatInt(total)}
              </button>
            )}
          </div>
        )}

        {!home && page.handled.length > 0 && (
          <details className="handled">
            <summary>Done this week ({page.handled.length})</summary>
            <ul>
              {page.handled.map((customer) => (
                <li key={customer.customer_id}>
                  <span>
                    <button
                      type="button"
                      className="row-open"
                      onClick={() => open(customer.customer_id)}
                    >
                      {customer.customer_id}
                    </button>{" "}
                    {customer.status === "called" ? "called" : "no answer"}
                  </span>
                  <button
                    type="button"
                    disabled={saving}
                    aria-label={`Undo for customer ${customer.customer_id}`}
                    onClick={() => save(customer.customer_id, "to_call")}
                  >
                    Undo
                  </button>
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>
      </div>

      {openId !== null ? (
        <CustomerPanel
          customerId={openId}
          card={card}
          error={cardError}
          asOf={page.as_of}
          saving={saving}
          notice={notice}
          onRecord={(status) => save(openId, status)}
          onClose={close}
          onPrevious={previousId === null ? null : () => open(previousId)}
          onNext={nextId === null ? null : () => open(nextId)}
        />
      ) : (
        children && <div className="desk-side">{children}</div>
      )}

        {notice}
      </div>
    </>
  );
}
