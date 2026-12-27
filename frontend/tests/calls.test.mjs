// Run with: npm test. State of the call list, kept in the address.
import assert from "node:assert/strict";
import { test } from "node:test";
import { callsExportQuery, callsQuery, callsSearch, parseCalls } from "../lib/calls.ts";

const DEFAULTS = { list: "week", segment: null, sort: "rank", customer: null };

test("this week's calls are the default and stay out of the address", () => {
  assert.deepEqual(parseCalls({}), DEFAULTS);
  assert.equal(callsSearch(DEFAULTS), "");
});

test("a state goes to the address and back", () => {
  const state = { list: "lost", segment: 2, sort: "spent", customer: 16754 };
  const search = callsSearch(state);
  assert.equal(search, "?list=lost&segment=2&sort=spent&customer=16754");
  assert.deepEqual(parseCalls(Object.fromEntries(new URLSearchParams(search))), state);
});

test("unknown values fall back to the defaults", () => {
  const params = { list: "vip", segment: "-1", sort: "name", customer: "12a" };
  assert.deepEqual(parseCalls(params), DEFAULTS);
  assert.equal(parseCalls({ list: ["call", "lost"] }).list, "call");
});

test("links of the previous version still open the right list", () => {
  assert.equal(parseCalls({ group: "now" }).list, "call");
  assert.equal(parseCalls({ group: "one_order" }).list, "one_order");
  assert.equal(parseCalls({ segment: "3", sort: "spend" }).sort, "spent");
  // a link to one group means the whole list of this group, not this week's calls
  assert.equal(parseCalls({ segment: "3" }).list, "call");
});

test("the week is the first calls of the list to call", () => {
  assert.equal(callsQuery(DEFAULTS, 25), "?list=call&this_week=true&sort=rank&limit=25");
  const lost = { ...DEFAULTS, list: "lost", segment: 1 };
  assert.equal(callsQuery(lost, 50), "?list=lost&segment=1&sort=rank&limit=50");
  assert.equal(callsExportQuery(lost), "?list=lost&segment=1&sort=rank");
});
