"use client"; // the chosen group is local state

import { useState } from "react";
import { formatInt, formatPercent } from "@/lib/format";
import { outOf, scoreGroups } from "@/lib/trust";
import type { CalibrationBin } from "@/lib/types";

const PEOPLE = 10; // drawn in each group

/** One person of the drawing. */
function Person({ came }: { came: boolean }) {
  return (
    <svg className={came ? "person has-come" : "person"} viewBox="0 0 20 24" aria-hidden="true">
      <circle cx="10" cy="6" r="4.6" />
      <path d="M1.5 23a8.5 9.5 0 0 1 17 0z" />
    </svg>
  );
}

/** Name of a group in a sentence: "the best scores", "group 4". */
function groupName(index: number, count: number): string {
  if (index === 0) return "the best scores";
  return index === count - 1 ? "the lowest scores" : `group ${index + 1}`;
}

/** Ten groups of customers, best score first; ten people each, coloured when they ordered again. */
export default function PeopleGroups({ bins }: { bins: CalibrationBin[] }) {
  const groups = scoreGroups(bins);
  const [chosen, setChosen] = useState(0);
  const group = groups[chosen];
  return (
    <>
      <p className="people-answer" aria-live="polite">
        Of the customers with {groupName(chosen, groups.length)},{" "}
        <strong>
          {outOf(group.rate, PEOPLE)} in {PEOPLE}
        </strong>{" "}
        ordered again ({formatPercent(group.rate, 0)} of {formatInt(group.n)}).
      </p>
      <div className="people" role="group" aria-label="Groups of customers, best score first">
        {groups.map((bin, i) => (
          <button
            key={i}
            type="button"
            aria-pressed={i === chosen}
            aria-label={`Group ${i + 1}: ${outOf(bin.rate, PEOPLE)} in ${PEOPLE} ordered again`}
            onClick={() => setChosen(i)}
            onMouseEnter={() => setChosen(i)}
          >
            {Array.from({ length: PEOPLE }, (_, person) => (
              // The coloured people stand at the bottom, like the bars of a chart
              <Person key={person} came={PEOPLE - person <= outOf(bin.rate, PEOPLE)} />
            ))}
            <span>{i + 1}</span>
          </button>
        ))}
      </div>
      <p className="people-scale" aria-hidden="true">
        <span>Best score</span>
        <span>Lowest score</span>
      </p>
      <ul className="legend">
        <li>
          <Person came /> Ordered again
        </li>
        <li>
          <Person came={false} /> Did not
        </li>
      </ul>
    </>
  );
}
