// Run with: npm test. Figures of the dashboard, and who may record an action.
import assert from "node:assert/strict";
import { test } from "node:test";
import { monthFigures, pairs, slots } from "../lib/dashboard.ts";
import { isCrossSite } from "../lib/crossSite.ts";

const month = (name, revenue, n_invoices = 10, n_customers = 5, complete = true) => ({
  month: name, revenue, n_invoices, n_customers, complete,
});

test("the last complete month is compared with the same month a year before", () => {
  const months = [month("2010-11", 1000), month("2011-10", 700), month("2011-11", 1100),
    month("2011-12", 200, 1, 1, false)];
  const figures = monthFigures(months);
  assert.equal(figures.month, "2011-11");
  assert.equal(figures.sales.value, 1100);
  assert.ok(Math.abs(figures.sales.change - 0.1) < 1e-9);
  assert.equal(figures.average.value, 110);
});

test("no change is shown without a complete month a year before", () => {
  assert.equal(monthFigures([month("2011-11", 1100)]).sales.change, null);
  const partial = [month("2010-11", 500, 5, 5, false), month("2011-11", 1100)];
  assert.equal(monthFigures(partial).sales.change, null);
  assert.equal(monthFigures([month("2011-12", 200, 1, 1, false)]), null);
});

test("one slot per call of the week, the treated ones first", () => {
  const week = { target: 5, done: 3, left: 2 };
  const handled = [{ customer_id: 1, status: "called" }, { customer_id: 2, status: "no_answer" }];
  assert.deepEqual(slots(week, handled), ["called", "no_answer", "do_not_contact", "left", "left"]);
  // more calls than planned: no negative number of slots
  assert.equal(slots({ target: 2, done: 3, left: 0 }, handled).length, 3);
});

test("a pair of products is listed once, in its most frequent direction", () => {
  const rule = (a, b, confidence) => ({ antecedent: [a], consequent: b, confidence });
  const kept = pairs([rule("A", "B", 0.6), rule("B", "A", 0.7), rule("C", "D", 0.3)], 5);
  assert.deepEqual(kept.map((r) => r.antecedent[0] + r.consequent), ["BA", "CD"]);
  assert.equal(pairs([rule("A", "B", 0.6), rule("C", "D", 0.3)], 1).length, 1);
});

const request = (headers) => new Request("http://shop.test/api", { method: "POST", headers });

test("another site cannot record an action", () => {
  assert.equal(isCrossSite(request({ "sec-fetch-site": "cross-site" })), true);
  assert.equal(isCrossSite(request({ "sec-fetch-site": "same-origin" })), false);
  assert.equal(isCrossSite(request({ origin: "http://evil.test", "x-host": "shop.test" })), true);
  assert.equal(isCrossSite(request({ origin: "null" })), true);
  assert.equal(isCrossSite(request({})), false); // not a browser
});
