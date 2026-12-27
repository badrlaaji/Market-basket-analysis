import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { CallPage, StatusName } from "@/lib/types";

const LEAVE_MS = 220; // time for the row to leave (see .is-leaving in dashboard.css)

/** GET /api/calls; throws on an error status. */
async function fetchCalls(query: string): Promise<CallPage> {
  const response = await fetch(`/api/calls${query}`);
  if (!response.ok) throw new Error(`status ${response.status}`);
  return response.json() as Promise<CallPage>;
}

/** Show a new list; the rows that stay slide to their new place (not under an open dialog). */
function slide(show: () => void): void {
  const still =
    !document.startViewTransition ||
    document.querySelector("dialog[open]") !== null ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still) show();
  else document.startViewTransition(() => flushSync(show));
}

/**
 * One call list, always as the server sees it: after each action the list is read
 * again, so the week, the counts and the rows never disagree.
 */
export function useCalls(initialPage: CallPage, query: string) {
  const [page, setPage] = useState(initialPage);
  const [shownQuery, setShownQuery] = useState(query);
  const [leaving, setLeaving] = useState<number | null>(null); // customer just treated
  const [error, setError] = useState("");
  const latest = useRef(0); // number of the last request: an older answer is ignored

  const load = useCallback((wanted: string, moving = false): Promise<void> => {
    const request = ++latest.current;
    return fetchCalls(wanted)
      .then((body) => {
        if (request !== latest.current) return;
        const show = () => {
          setPage(body);
          setShownQuery(wanted);
          setError("");
          setLeaving(null);
        };
        if (moving) slide(show);
        else show();
      })
      .catch(() => {
        if (request !== latest.current) return;
        setError("The list could not be loaded. Check the connection, then reload the page.");
      });
  }, []);

  // On arrival too: going back to this page may show a copy older than the last action
  useEffect(() => {
    load(query);
  }, [query, load]);

  /** Save an action; false if it was not saved (the list then stays as it was). */
  async function record(id: number, status: StatusName): Promise<boolean> {
    if (status !== "to_call") setLeaving(id); // the row reacts to the click at once
    const left = new Promise((done) => setTimeout(done, LEAVE_MS));
    try {
      const response = await fetch(`/api/customers/${id}/status`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!response.ok) throw new Error(`status ${response.status}`);
    } catch {
      setLeaving(null);
      setError(`Customer ${id} was not saved. Check the connection, then try again.`);
      return false;
    }
    await left; // the row is gone before the others move up
    await load(query, true);
    setLeaving(null);
    return true;
  }

  return { page, loading: shownQuery !== query, leaving, error, record };
}
