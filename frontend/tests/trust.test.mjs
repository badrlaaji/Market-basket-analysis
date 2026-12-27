// The figures of "Can I trust these numbers?" and of the small order charts.
import assert from "node:assert/strict";
import test from "node:test";
import { rhythm, seasons } from "../lib/dashboard.ts";
import { cameBackAmong, outOf, scoreGroups } from "../lib/trust.ts";

test("order days are placed on a two-year line that ends today", () => {
  const orders = [{ day: "2009-12-01", amount: 1 }, { day: "2010-12-10", amount: 1 }, { day: "2011-12-10", amount: 1 }];
  const places = rhythm(orders, "2011-12-10", 730);
  assert.equal(places.length, 2); // the first one is older than two years
  assert.ok(Math.abs(places[0] - 0.5) < 1e-9);
  assert.equal(places[1], 1);
});

test("each month of the last year is put beside the same month a year before", () => {
  const month = (name, revenue, complete = true) => ({ month: name, revenue, n_invoices: 1, n_customers: 1, complete });
  const { year, rows } = seasons([month("2009-12", 9), month("2010-01", 5), month("2011-01", 6), month("2011-12", 2, false)]);
  assert.equal(year, 2011);
  assert.equal(rows.length, 12);
  assert.deepEqual([rows[0].label, rows[0].now, rows[0].before], ["Jan", 6, 5]);
  assert.deepEqual([rows[11].now, rows[11].partial, rows[11].before], [null, 2, null]); // 2009 is not "a year before"
  assert.equal(rows[5].now, null);
});

test("a rate becomes a number of people", () => {
  assert.equal(outOf(0.9219, 10), 9);
  assert.equal(outOf(0.0895, 10), 1);
  assert.equal(outOf(0.7845, 100), 78);
});

test("the groups of customers go from the highest score to the lowest", () => {
  const bins = [{ proba_mean: 0.1 }, { proba_mean: 0.9 }, { proba_mean: 0.5 }];
  assert.deepEqual(scoreGroups(bins).map((bin) => bin.proba_mean), [0.9, 0.5, 0.1]);
  assert.equal(bins[0].proba_mean, 0.1); // the original is not changed
});

test("share who came back among the first customers contacted, between two points of the curve", () => {
  // 100 buyers: 10 % found at precision 1 = 10 contacted; 30 % found at 0.6 = 50 contacted
  const curve = [{ x: 0, y: 1 }, { x: 0.1, y: 1 }, { x: 0.3, y: 0.6 }];
  assert.equal(cameBackAmong(curve, 100, 10), 1);
  assert.ok(Math.abs(cameBackAmong(curve, 100, 30) - 0.8) < 1e-9);
  assert.equal(cameBackAmong(curve, 100, 500), 0.6); // after the last point: the last value
});
