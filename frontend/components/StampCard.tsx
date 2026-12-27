// No hooks and no "use client": rendered inside CallDesk (client).
import type { ReactNode } from "react";
import Icon from "@/components/Icon";
import Meter from "@/components/Meter";
import { slots, type Slot } from "@/lib/dashboard";
import { formatPounds } from "@/lib/format";
import type { HandledCustomer, Week } from "@/lib/types";

const SLOT_CLASS: Record<Slot, string> = {
  left: "stamp",
  to_call: "stamp",
  called: "stamp is-called",
  no_answer: "stamp is-no-answer",
  do_not_contact: "stamp is-excluded",
};

/** "3 called, 1 without an answer, 1 not to contact." */
function summary(week: Week, handled: HandledCustomer[]): string {
  const called = handled.filter((customer) => customer.status === "called").length;
  const tried = handled.length - called;
  const excluded = week.done - handled.length;
  const parts = [
    `${called} called`,
    tried > 0 && `${tried} without an answer`,
    excluded > 0 && `${excluded} not to contact`,
  ];
  return `${parts.filter(Boolean).join(", ")}.`;
}

/** The week as the shop's loyalty card, with the figures beside it and the button to go on. */
export default function StampCard({
  week,
  handled,
  stake,
  onStart,
  children,
}: {
  week: Week;
  handled: HandledCustomer[];
  stake: number | null; // money at stake in the calls left; null: not known on this list
  onStart: (() => void) | null; // null: nobody left to call
  children?: ReactNode; // home: the figures of the month
}) {
  // The key names the kind and its rank: only a new stamp is added to the page, and drops in
  const seen: Partial<Record<Slot, number>> = {};
  const stamps = slots(week, handled).map((slot) => {
    seen[slot] = (seen[slot] ?? 0) + 1;
    return { key: `${slot}-${seen[slot]}`, className: SLOT_CLASS[slot] };
  });
  const total = week.done + week.left;

  return (
    <section
      className={children ? "panel week-panel has-figures" : "panel week-panel"}
      aria-labelledby="week-title"
    >
      <div className="stamp-card">
        <h2 id="week-title" className="stamp-title">
          {week.left === 0
            ? "This week’s calls are done"
            : `${week.left} ${week.done > 0 ? "more " : ""}${week.left === 1 ? "customer" : "customers"} to call`}
        </h2>
        <div className="stamps" aria-hidden="true">
          {stamps.map(({ key, className }) => (
            <span key={key} className={className} />
          ))}
        </div>
        <p>
          {week.left === 0
            ? "The next ones arrive with the next sales."
            : stake !== null && `${formatPounds(stake)} of yearly sales could go with them`}
        </p>
      </div>
      {children}
      <div className="week-progress">
        <div>
          <Meter share={total > 0 ? week.done / total : 0} />
          <p>
            <span>{week.done > 0 ? summary(week, handled) : "Calls done this week"}</span>
            <strong>
              {week.done} / {total}
            </strong>
          </p>
        </div>
        {onStart && (
          <button type="button" className="button-primary stamp-start" onClick={onStart}>
            <Icon name="phone" />
            {week.done > 0 ? "Call the next one" : "Start calling"}
          </button>
        )}
      </div>
    </section>
  );
}
