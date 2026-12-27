import Link from "next/link";
import Icon, { type IconName } from "@/components/Icon";
import { callsSearch, parseCalls } from "@/lib/calls";
import { formatInt } from "@/lib/format";
import type { CallList } from "@/lib/types";

const TILES: { list: CallList; icon: IconName; tone: string; name: string; hint: string }[] = [
  { list: "call", icon: "phone", tone: "accent", name: "To call", hint: "late on their rhythm" },
  { list: "lost", icon: "clock", tone: "coral", name: "Lost", hint: "silent for a year" },
  { list: "one_order", icon: "repeat", tone: "gold", name: "One order", hint: "never came back" },
];

/** The three lists of customers as tiles, each one opens its list. */
export default function ListTiles({ counts }: { counts: Record<CallList, number> }) {
  return (
    <section aria-labelledby="lists-title">
      <h2 id="lists-title" className="side-title">Your lists</h2>
      <ul className="tiles">
        {TILES.map(({ list, icon, tone, name, hint }) => (
          <li key={list}>
            <Link href={`/win-back${callsSearch({ ...parseCalls({}), list })}`} className="tile">
              <strong>{formatInt(counts[list])}</strong>
              <span className="note">{hint}</span>
              <span className={`tile-icon tone-${tone}`}>
                <Icon name={icon} />
              </span>
              <span className="tile-name">{name}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
