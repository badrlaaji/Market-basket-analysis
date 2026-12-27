"use client"; // dialog, keyboard and focus of the customer card

import Link from "next/link";
import { useEffect, useRef, type KeyboardEvent, type ReactNode } from "react";
import CustomerCardBody from "@/components/CustomerCardBody";
import Icon from "@/components/Icon";
import { formatDate } from "@/lib/format";
import type { CustomerCard, CustomerStatus, StatusName } from "@/lib/types";
import { useNarrow } from "@/lib/useNarrow";

const STATUS_TEXT: Record<StatusName, string> = {
  to_call: "",
  called: "Called",
  no_answer: "No answer",
  do_not_contact: "Do not contact: this customer is on no list and in no file",
};

/** What was done with this customer, and the way back. */
function StatusLine({
  status,
  asOf,
  saving,
  onUndo,
}: {
  status: CustomerStatus;
  asOf: string;
  saving: boolean;
  onUndo: () => void;
}) {
  const when = status.as_of === asOf ? "this week" : `on ${formatDate(status.as_of)}`;
  return (
    <p className="card-status">
      <span>
        {STATUS_TEXT[status.status]}
        {status.status === "do_not_contact" ? "." : ` ${when}.`}
      </span>
      <button type="button" disabled={saving} onClick={onUndo}>
        {status.status === "do_not_contact" ? "Allow contact again" : "Undo"}
      </button>
    </p>
  );
}

/**
 * Customer card next to the list (computer: non-modal <aside>), or full screen
 * on a phone (<dialog> + showModal: focus, Escape and focus return by the browser).
 */
export default function CustomerPanel({
  customerId,
  card,
  error,
  asOf,
  saving,
  notice,
  onRecord,
  onClose,
  onPrevious,
  onNext,
}: {
  customerId: number;
  card: CustomerCard | null; // null while it loads
  error: string;
  asOf: string; // date of the data
  saving: boolean;
  notice: ReactNode; // last action saved, with Undo
  onRecord: (status: StatusName) => void;
  onClose: () => void;
  onPrevious: (() => void) | null; // null: first of the list
  onNext: (() => void) | null;
}) {
  const narrow = useNarrow();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const loaded = card !== null && card.customer_id === customerId;
  const status = loaded && card.status?.status !== "to_call" ? card.status : null;

  // Phone: open as a modal dialog; its "close" event (Escape, button) closes the card
  useEffect(() => {
    const dialog = dialogRef.current;
    if (narrow && dialog && !dialog.open) dialog.showModal();
  }, [narrow]);

  // Another customer: back to the top of the card, and the focus on its title
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: 0 });
    titleRef.current?.focus({ preventScroll: true });
  }, [narrow, customerId]);

  /** Phone: close the dialog (its close event calls onClose); computer: close the panel. */
  function requestClose() {
    if (narrow && dialogRef.current?.open) dialogRef.current.close();
    else onClose();
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape" && !narrow) {
      event.preventDefault();
      onClose();
    }
  }

  const titleId = "customer-title";
  const content: ReactNode = (
    <>
      <div className="panel-head">
        <h2 id={titleId} ref={titleRef} tabIndex={-1}>
          Customer <span className="num-id">{customerId}</span>
        </h2>
        <div className="panel-tools">
          <button
            type="button"
            className="icon-button"
            onClick={onPrevious ?? undefined}
            disabled={!onPrevious}
            aria-label="Previous customer"
          >
            <Icon name="previous" />
          </button>
          <button
            type="button"
            className="icon-button"
            onClick={onNext ?? undefined}
            disabled={!onNext}
            aria-label="Next customer"
          >
            <Icon name="next" />
          </button>
          <button
            type="button"
            className="icon-button"
            onClick={requestClose}
            aria-label="Close the card"
          >
            <Icon name="close" />
          </button>
        </div>
      </div>
      <div
        ref={scrollRef}
        className={loaded || error ? "panel-scroll" : "panel-scroll is-loading"}
        aria-busy={!loaded && !error}
      >
        {error && (
          <p className="error-text" role="alert">
            {error}
          </p>
        )}
        {status && (
          <StatusLine
            status={status}
            asOf={asOf}
            saving={saving}
            onUndo={() => onRecord("to_call")}
          />
        )}
        {card && !error && <CustomerCardBody card={card} />}
        {!card && !error && <div className="skeleton skeleton-card" />}
        {card && !error && (
          <p className="note">
            The chance ranks customers well but is not an exact forecast.{" "}
            <Link href="/model">How reliable is it?</Link>
          </p>
        )}
      </div>
      {loaded && !status && (
        <div className="panel-actions">
          <button
            type="button"
            className="button-primary"
            disabled={saving}
            onClick={() => onRecord("called")}
          >
            <Icon name="check" /> Called
          </button>
          <button type="button" disabled={saving} onClick={() => onRecord("no_answer")}>
            <Icon name="missed" /> No answer
          </button>
          <button
            type="button"
            className="button-quiet"
            disabled={saving}
            onClick={() => onRecord("do_not_contact")}
          >
            Do not contact
          </button>
        </div>
      )}
    </>
  );

  return narrow ? (
    <dialog
      ref={dialogRef}
      className="customer-dialog"
      aria-labelledby={titleId}
      onClose={onClose}
    >
      {content}
      {notice}
    </dialog>
  ) : (
    <aside className="customer-panel" aria-labelledby={titleId} onKeyDown={onKeyDown}>
      {content}
    </aside>
  );
}
