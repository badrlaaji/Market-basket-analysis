// Run with: npm test. Counts read naturally on the customer card.
import assert from "node:assert/strict";
import { test } from "node:test";
import { formatCount } from "../lib/format.ts";

test("one order, two orders", () => {
  assert.equal(formatCount(1, "order"), "1 order");
  assert.equal(formatCount(2, "order"), "2 orders");
  assert.equal(formatCount(1200, "order"), "1,200 orders");
});
