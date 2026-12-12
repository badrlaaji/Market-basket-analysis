// Run with: npm test. The win-back list choice is kept in the address.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  atRiskExportQuery,
  atRiskQuery,
  parseWinBack,
  WEEKLY_CALLS,
  winBackSearch,
} from "../lib/queries.ts";

test("the list to call now is the default and stays out of the address", () => {
  const state = parseWinBack({});
  assert.equal(state.group, "now");
  assert.equal(winBackSearch(state), "");
});

test("another list is read from the address and written back", () => {
  const state = parseWinBack({ group: "lost" });
  assert.equal(state.group, "lost");
  assert.equal(winBackSearch(state), "?group=lost");
  assert.equal(parseWinBack({ group: ["one_order", "lost"] }).group, "one_order");
});

test("an unknown list falls back to the default", () => {
  assert.equal(parseWinBack({ group: "gone" }).group, "now");
});

test("the API query carries the list", () => {
  assert.equal(
    atRiskQuery(0.3, null, "stake", "one_order"),
    "?threshold=0.30&top=50&sort=stake&group=one_order",
  );
});

test("this week's calls: the same list, only the first rows", () => {
  const state = parseWinBack({ sort: "stake" });
  assert.equal(atRiskExportQuery(state), "?threshold=0.30&sort=stake&group=now");
  assert.equal(
    atRiskExportQuery(state, WEEKLY_CALLS),
    `?threshold=0.30&sort=stake&group=now&top=${WEEKLY_CALLS}`,
  );
});
