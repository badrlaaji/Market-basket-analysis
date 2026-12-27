// No hooks and no "use client": rendered inside CallTable (client).
import { rhythm } from "@/lib/dashboard";
import type { OrderDay } from "@/lib/types";

const DAYS = 730; // same two years on every row, so that rows compare

/** One tick per order over two years, then the silence in red; the text beside it says the same. */
export default function RhythmStrip({ orders, asOf }: { orders: OrderDay[]; asOf: string }) {
  const places = rhythm(orders, asOf, DAYS);
  const last = places.at(-1) ?? 0;
  return (
    <svg className="rhythm" viewBox="0 0 200 18" preserveAspectRatio="none" aria-hidden="true">
      <rect className="rhythm-silence" x={last * 200} y="0" width={200 - last * 200} height="18" />
      {places.map((place, i) => (
        <line key={i} x1={place * 200} x2={place * 200} y1="3" y2="18" />
      ))}
    </svg>
  );
}
