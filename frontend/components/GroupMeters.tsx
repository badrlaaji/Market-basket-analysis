import Link from "next/link";
import Meter from "@/components/Meter";
import TileIcon, { type TileIconName } from "@/components/TileIcon";
import { formatInt, formatPercent } from "@/lib/format";
import type { SegmentProfile } from "@/lib/types";

const GROUP_ICONS: Record<string, TileIconName> = {
  Champions: "crown",
  Promising: "sprout",
  "At risk": "hourglass",
  Lost: "moon",
};

/** The customer groups: what each one brings, and how many they are. */
export default function GroupMeters({ profiles }: { profiles: SegmentProfile[] }) {
  return (
    <section aria-labelledby="groups-title">
      <h2 id="groups-title" className="side-title">Who brings the sales</h2>
      <ul className="meter-list">
        {profiles.map((profile) => (
          <li key={profile.segment}>
            <TileIcon
              name={GROUP_ICONS[profile.segment_name] ?? "person"}
              tone={`seg-${profile.segment}`}
            />
            <div>
              <Meter share={profile.revenue_share} tone={`seg-${profile.segment}`} />
              <Link href={`/segments?segment=${profile.segment}`}>{profile.segment_name}</Link>
              <span className="note"> {formatInt(profile.n_customers)} customers</span>
            </div>
            <strong>{formatPercent(profile.revenue_share, 0)}</strong>
          </li>
        ))}
      </ul>
    </section>
  );
}
