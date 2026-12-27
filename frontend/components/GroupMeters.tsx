import Link from "next/link";
import Icon from "@/components/Icon";
import Meter from "@/components/Meter";
import { formatInt, formatPercent } from "@/lib/format";
import type { SegmentProfile } from "@/lib/types";

/** The customer groups: what each one brings, and how many they are. */
export default function GroupMeters({ profiles }: { profiles: SegmentProfile[] }) {
  return (
    <section aria-labelledby="groups-title">
      <h2 id="groups-title" className="side-title">Who brings the sales</h2>
      <ul className="meter-list">
        {profiles.map((profile) => (
          <li key={profile.segment}>
            <span className={`tile-icon tone-seg-${profile.segment}`}>
              <Icon name="person" />
            </span>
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
