import Link from "next/link";
import { formatInt, formatPercent } from "@/lib/format";
import type { SegmentProfile } from "@/lib/types";

/** The customer groups: how many they are, and what they bring. */
export default function GroupTable({ profiles }: { profiles: SegmentProfile[] }) {
  return (
    <section className="panel side-panel" aria-labelledby="groups-title">
      <h2 id="groups-title">Your customers</h2>
      <table className="group-table">
        <thead>
          <tr>
            <th scope="col">Group</th>
            <th scope="col" className="num">Customers</th>
            <th scope="col" className="num">Of the sales</th>
          </tr>
        </thead>
        <tbody>
          {profiles.map((profile) => (
            <tr key={profile.segment}>
              <th scope="row">
                <span className={`swatch seg-${profile.segment}`} aria-hidden="true" />{" "}
                <Link href={`/segments?segment=${profile.segment}`}>{profile.segment_name}</Link>
              </th>
              <td className="num">{formatInt(profile.n_customers)}</td>
              <td className="num">{formatPercent(profile.revenue_share, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
