// No hooks and no "use client": rendered inside CallDesk (client).
import Icon from "@/components/Icon";
import { callsExportQuery, type CallState, type ListTab } from "@/lib/calls";
import { formatInt } from "@/lib/format";
import type { CallPage, CallSort, SegmentProfile } from "@/lib/types";

const SORT_LABELS: Record<CallSort, string> = {
  rank: "Most at stake",
  spent: "Spent the most",
  recent: "Ordered most recently",
};

/** Which list, which group, in which order, and the file for the team. */
export default function CallFilters({
  state,
  page,
  profiles,
  onChange,
}: {
  state: CallState;
  page: CallPage;
  profiles: SegmentProfile[];
  onChange: (change: Partial<CallState>) => void;
}) {
  const tabs: [ListTab, string, number][] = [
    ["week", "This week", Math.min(page.week.left, page.counts.call)],
    ["call", "All to call", page.counts.call],
    ["lost", "Lost", page.counts.lost],
    ["one_order", "One order only", page.counts.one_order],
  ];
  return (
    <div className="desk-filters">
      <fieldset className="list-choice">
        <legend className="visually-hidden">Which list</legend>
        {tabs.map(([key, label, count]) => (
          <label key={key} className={key === state.list ? "is-checked" : undefined}>
            <input
              type="radio"
              name="list"
              value={key}
              checked={key === state.list}
              onChange={() => onChange({ list: key })}
            />
            {label} <span className="count">{formatInt(count)}</span>
          </label>
        ))}
      </fieldset>
      <div className="desk-selects">
        <label className="field">
          Group
          <select
            name="segment"
            value={state.segment ?? ""}
            onChange={(e) =>
              onChange({ segment: e.target.value === "" ? null : Number(e.target.value) })
            }
          >
            <option value="">All groups</option>
            {profiles.map((profile) => (
              <option key={profile.segment} value={profile.segment}>
                {profile.segment_name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Call first
          <select
            name="sort"
            value={state.sort}
            onChange={(e) => onChange({ sort: e.target.value as CallSort })}
          >
            {(Object.keys(SORT_LABELS) as CallSort[]).map((key) => (
              <option key={key} value={key}>
                {SORT_LABELS[key]}
              </option>
            ))}
          </select>
        </label>
        <a className="button button-icon" href={`/api/calls/export${callsExportQuery(state)}`} download>
          <Icon name="download" /> Excel file
        </a>
      </div>
    </div>
  );
}
