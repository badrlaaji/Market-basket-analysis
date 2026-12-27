// Figures of "Can I trust these numbers?", computed from the test of the score.
import type { CalibrationBin, CurvePoint } from "@/lib/types";

/** 0.92 → 9 people out of 10. */
export function outOf(rate: number, people: number): number {
  return Math.round(rate * people);
}

/** The ten groups of the test, highest score first. */
export function scoreGroups(bins: CalibrationBin[]): CalibrationBin[] {
  return [...bins].sort((a, b) => b.proba_mean - a.proba_mean);
}

/**
 * Share who ordered again among the first customers contacted.
 * On a precision-recall curve, contacted = recall × buyers / precision.
 */
export function cameBackAmong(curve: CurvePoint[], buyers: number, contacted: number): number {
  const points = curve
    .filter((point) => point.y > 0)
    .map((point) => ({ contacted: (point.x * buyers) / point.y, rate: point.y }))
    .sort((a, b) => a.contacted - b.contacted);
  const after = points.findIndex((point) => point.contacted >= contacted);
  if (after === -1) return points[points.length - 1].rate;
  if (after === 0) return points[0].rate;
  const [from, to] = [points[after - 1], points[after]];
  const way = (contacted - from.contacted) / (to.contacted - from.contacted);
  return from.rate + way * (to.rate - from.rate);
}
