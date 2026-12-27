// No hooks and no "use client": rendered inside CallDesk (client).
import { slots, type Slot } from "@/lib/dashboard";
import type { HandledCustomer, Week } from "@/lib/types";

const SLOT_CLASS: Record<Slot, string> = {
  left: "stamp",
  to_call: "stamp",
  called: "stamp is-called",
  no_answer: "stamp is-no-answer",
  do_not_contact: "stamp is-excluded",
};

/** The calls of the week as a loyalty card: one stamp per customer treated, 5 per row block. */
export default function WeekCard({ week, handled }: { week: Week; handled: HandledCustomer[] }) {
  const called = handled.filter((customer) => customer.status === "called").length;
  const tried = handled.length - called;

  return (
    <div className="week-card">
      <p className="week-count" aria-live="polite">
        <strong>{week.done}</strong> of {week.target} done
      </p>
      <div className="stamps" aria-hidden="true">
        {slots(week, handled).map((slot, i) => (
          <span key={i} className={SLOT_CLASS[slot]} />
        ))}
      </div>
      <p className="note">
        {week.done === 0
          ? "One stamp per customer you deal with."
          : `${called} called, ${tried} without an answer` +
            (week.done > handled.length ? `, ${week.done - handled.length} not to contact` : "")}
      </p>
    </div>
  );
}
