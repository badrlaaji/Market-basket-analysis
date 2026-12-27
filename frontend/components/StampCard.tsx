// No hooks and no "use client": rendered inside CallDesk (client).
import Icon from "@/components/Icon";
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

/** The week as the shop's loyalty card: one stamp per customer dealt with, one button to go on. */
export default function StampCard({
  week,
  handled,
  stake,
  title: Title,
  onStart,
}: {
  week: Week;
  handled: HandledCustomer[];
  stake: number | null; // money at stake in the calls left; null: not known on this list
  title: "h1" | "h2";
  onStart: (() => void) | null; // null: nobody left to call
}) {
  // The key names the kind and its rank: only a new stamp is added to the page, and drops in
  const seen: Partial<Record<Slot, number>> = {};
  const stamps = slots(week, handled).map((slot) => {
    seen[slot] = (seen[slot] ?? 0) + 1;
    return { key: `${slot}-${seen[slot]}`, className: SLOT_CLASS[slot] };
  });
  return (
    <section className={Title === "h1" ? "stamp-card is-large" : "stamp-card"}>
      <div className="stamp-text">
        <Title className="stamp-title">
          {week.left === 0
            ? "This week’s calls are done"
            : `${week.left} ${week.done > 0 ? "more " : ""}${week.left === 1 ? "customer" : "customers"} to call this week`}
        </Title>
        <p>
          {week.done > 0 && `${summary(week, handled)} `}
          {week.left > 0 &&
            stake !== null &&
            `${formatPounds(stake)} of yearly sales could go with them.`}
          {week.left === 0 && " The next ones arrive with the next sales."}
        </p>
      </div>
      <div className="stamps" aria-hidden="true">
        {stamps.map(({ key, className }) => (
          <span key={key} className={className} />
        ))}
      </div>
      {onStart && (
        <button type="button" className="button-primary stamp-start" onClick={onStart}>
          <Icon name="phone" />
          {week.done > 0 ? "Call the next one" : "Start calling"}
        </button>
      )}
    </section>
  );
}
