// Checks the browser port (docs/planner.js) gives exactly the same answers
// as the Python planner. Run with:  node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { recommend } from "../docs/planner.js";

const read = p => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf-8"));
const dests = read("../docs/data/destinations.json");
const cases = read("./golden_cases.json");

test(`JS planner matches Python on ${cases.length} cases`, () => {
  for (const { prefs, expected } of cases) {
    const got = recommend(dests, prefs).map(r => [r.name, r.suggestedMonths, r.note]);
    assert.deepEqual(got, expected, JSON.stringify(prefs));
  }
});
