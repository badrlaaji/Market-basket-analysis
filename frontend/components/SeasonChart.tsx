"use client"; // Recharts measures the page and handles hover

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";
import { seasons, type SeasonRow } from "@/lib/dashboard";
import { formatCompactPounds, formatPounds } from "@/lib/format";
import type { Month } from "@/lib/types";

type Point = SeasonRow & { dashed: number | null }; // the partial month and the link to it

/** The month before a partial one starts the dashed line. */
function toPoints(rows: SeasonRow[]): Point[] {
  return rows.map((row, i) => ({
    ...row,
    dashed: row.partial ?? (rows[i + 1]?.partial != null ? row.now : null),
  }));
}

/** The last year of sales over the year before: the season, and where this year is ahead. */
export default function SeasonChart({ months }: { months: Month[] }) {
  const { year, rows } = seasons(months);

  /** Hover card: this year first, then the year before. */
  function SeasonTooltip({ active, payload }: TooltipContentProps) {
    const point = payload?.[0]?.payload as Point | undefined;
    if (!active || !point) return null;
    const now = point.now ?? point.partial;
    return (
      <div className="chart-tooltip">
        {now !== null && <strong>{formatPounds(now)}</strong>}
        {point.label} {year}
        {point.partial !== null && " (partial month)"}
        <br />
        {point.before === null
          ? "No figure a year before"
          : `${formatPounds(point.before)} in ${point.label} ${year - 1}`}
      </div>
    );
  }

  return (
    <>
      <ul className="legend" aria-label="Lines">
        <li>
          <span className="swatch tone-accent" aria-hidden="true" /> {year}
        </li>
        <li>
          <span className="swatch is-before" aria-hidden="true" /> {year - 1}
        </li>
      </ul>
      <ComposedChart
        responsive
        style={{ width: "100%", height: 300 }}
        data={toPoints(rows)}
        margin={{ top: 12, right: 16, bottom: 0, left: 0 }}
        accessibilityLayer
      >
        <defs>
          <linearGradient id="season-fill" x1="0" y1="0" x2="0" y2="1">
            <stop className="season-from" offset="0%" />
            <stop className="season-to" offset="100%" />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} className="grid" />
        <XAxis dataKey="label" tickLine={false} minTickGap={12} />
        <YAxis
          width={60}
          tickLine={false}
          axisLine={false}
          tickFormatter={(value: number) => formatCompactPounds(value)}
          domain={[0, "auto"]}
        />
        <Tooltip content={SeasonTooltip} cursor={{ className: "line-cursor" }} />
        <Line dataKey="before" className="season-before" strokeWidth={2} dot={false} isAnimationActive={false} />
        <Area dataKey="now" className="season-now" fill="url(#season-fill)" strokeWidth={3} isAnimationActive={false} />
        <Line dataKey="dashed" className="season-now" strokeWidth={3} strokeDasharray="6 6" dot={false} isAnimationActive={false} />
      </ComposedChart>
    </>
  );
}
