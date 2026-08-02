import assert from "node:assert/strict";
import test from "node:test";

import {
  formatPercent,
  optionalNumber,
  parseCommaList,
  parseJsonObject,
} from "../.tmp-tests/lib/format.js";

test("parseCommaList trims empty entries", () => {
  assert.deepEqual(parseCommaList("liquidity_sweep, mss, , fvg "), [
    "liquidity_sweep",
    "mss",
    "fvg",
  ]);
});

test("parseJsonObject accepts only object JSON", () => {
  assert.deepEqual(parseJsonObject('{"session":"London"}'), {
    ok: true,
    value: { session: "London" },
    error: null,
  });
  assert.equal(parseJsonObject("[1,2]").ok, false);
  assert.equal(parseJsonObject("not json").ok, false);
});

test("optionalNumber converts blank and numeric fields", () => {
  assert.equal(optionalNumber(""), null);
  assert.equal(optionalNumber(" 1.25 "), 1.25);
  assert.equal(optionalNumber("not-a-number"), null);
});

test("formatPercent keeps historical estimate wording numeric", () => {
  assert.equal(formatPercent(0.625), "62.5%");
  assert.equal(formatPercent(null), "N/A");
});
