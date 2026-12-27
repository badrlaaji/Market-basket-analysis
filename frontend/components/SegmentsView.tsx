"use client"; // the selected group drives the persona card and the analyst charts

import Link from "next/link";
import { useEffect, useState } from "react";
import AnalystDetails from "@/components/AnalystDetails";
import MigrationFlows from "@/components/MigrationFlows";
import PersonaCard from "@/components/PersonaCard";
import RevenueTreemap from "@/components/RevenueTreemap";
import RfmGrid from "@/components/RfmGrid";
import SegmentRadar from "@/components/SegmentRadar";
import SegmentScatter from "@/components/SegmentScatter";
import ShareBars from "@/components/ShareBars";
import SilhouetteChart from "@/components/SilhouetteChart";
import Tabs from "@/components/Tabs";
import Term from "@/components/Term";
import { formatDaysAgo, formatInt, formatPercent, formatPounds } from "@/lib/format";
import { topRevenueSegment } from "@/lib/insights";
import type { GridCell, KReport, MapPoint, SegmentProfile, Transitions } from "@/lib/types";

/** The groups in a table, the profile of the chosen one, then the charts for analysts. */
export default function SegmentsView({
  profiles,
  toCall,
  points,
  cells,
  kReport,
  transitions,
  initialSegment,
}: {
  initialSegment: number | null; // from the address (?segment=0), if it exists
  profiles: SegmentProfile[];
  toCall: Record<number, number>; // customers to call, per group
  points: MapPoint[];
  cells: GridCell[];
  kReport: KReport;
  transitions: Transitions;
}) {
  const [segment, setSegment] = useState(initialSegment ?? topRevenueSegment(profiles).segment);
  const selected = profiles.find((p) => p.segment === segment) ?? profiles[0];

  // The chosen group stays in the address: a link opens the same group
  useEffect(() => {
    const search = `?segment=${segment}`;
    if (window.location.search !== search) {
      window.history.replaceState(null, "", `${window.location.pathname}${search}`);
    }
  }, [segment]);

  return (
    <>
      <div className="split groups">
        <section className="panel" aria-labelledby="groups-title">
          <h2 id="groups-title" className="visually-hidden">
            The groups
          </h2>
          <div className="scroll-x">
            <table className="groups-table">
              <thead>
                <tr>
                  <th scope="col">Group</th>
                  <th scope="col" className="num">Customers</th>
                  <th scope="col" className="num">Of the sales</th>
                  <th scope="col" className="num">Typical spending</th>
                  <th scope="col" className="num">Typical last order</th>
                  <th scope="col" className="num">To call</th>
                </tr>
              </thead>
              <tbody>
                {profiles.map((p) => (
                  <tr key={p.segment} className={p.segment === segment ? "is-selected" : undefined}>
                    <th scope="row">
                      <button
                        type="button"
                        className="row-open"
                        aria-pressed={p.segment === segment}
                        onClick={() => setSegment(p.segment)}
                      >
                        <span className={`swatch seg-${p.segment}`} aria-hidden="true" />{" "}
                        {p.segment_name}
                      </button>
                    </th>
                    <td className="num">
                      {formatInt(p.n_customers)} ({formatPercent(p.customer_share, 0)})
                    </td>
                    <td className="num strong">{formatPercent(p.revenue_share, 0)}</td>
                    <td className="num">{formatPounds(p.monetary_median)}</td>
                    <td className="num">{formatDaysAgo(Math.round(p.recency_median))}</td>
                    <td className="num">
                      <Link
                        href={`/win-back?segment=${p.segment}`}
                        aria-label={`${toCall[p.segment]} ${p.segment_name} customers to call`}
                      >
                        {formatInt(toCall[p.segment])}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">
            Typical: half of the group is above, half is below. Groups come from how recently, how
            often and how much each customer ordered.
          </p>
        </section>
        <aside className="panel">
          <PersonaCard profile={selected} />
        </aside>
      </div>

      <AnalystDetails>
        <Tabs
          label="Group details"
          tabs={[
            {
              id: "share",
              label: "Customers and spending",
              content: (
                <>
                  <h3 className="tab-title">Share of the customers, share of the spending</h3>
                  <ShareBars profiles={profiles} />
                  <p className="note">
                    A short grey bar with a long coloured bar: the group brings much more than its
                    size.
                  </p>
                </>
              ),
            },
            {
              id: "map",
              label: "Where customers sit",
              content: (
                <>
                  <h3 className="tab-title">
                    The {selected.segment_name} by <Term id="recency">last order</Term> and{" "}
                    <Term id="frequency">number of orders</Term>
                  </h3>
                  <SegmentScatter points={points} selected={selected} />
                  <p className="note">
                    A sample of {formatInt(points.length)} customers, each group keeping its
                    share.
                  </p>
                </>
              ),
            },
            {
              id: "radar",
              label: "Group profile",
              content: (
                <>
                  <h3 className="tab-title">
                    The {selected.segment_name} against all customers (
                    <Term id="percentile">rank</Term>)
                  </h3>
                  <SegmentRadar profiles={profiles} selected={selected} />
                  <p className="note">
                    Filled: {selected.segment_name}. Outlines: the other groups.
                  </p>
                </>
              ),
            },
            { id: "grid", label: "RFM grid", content: <RfmGrid cells={cells} profiles={profiles} /> },
            { id: "treemap", label: "Spending map", content: <RevenueTreemap profiles={profiles} /> },
            {
              id: "migration",
              label: "Moves in 90 days",
              content: (
                <MigrationFlows transitions={transitions} profiles={profiles} focus={selected} />
              ),
            },
            {
              id: "k",
              label: `Why ${kReport.k} groups`,
              content: <SilhouetteChart report={kReport} />,
            },
          ]}
        />
      </AnalystDetails>
    </>
  );
}
