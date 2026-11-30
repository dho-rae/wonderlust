// Checks the browser port (docs/planner.js) gives exactly the same answers
// as the Python planner. Run with:  npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { recommend } from "../docs/planner.js";

const read = p => JSON.parse(readFileSync(new URL(p, import.meta.url), "utf-8"));
const { destinations } = read("../docs/data/destinations.json");
const origins = read("../docs/data/countries.json");
const cases = read("./golden_cases.json");

test(`JS planner matches Python on ${cases.length} cases`, () => {
  for (const { prefs: { country, ...rest }, expected } of cases) {
    const prefs = { ...rest, origin: origins[country] };
    const got = recommend(destinations, prefs).slice(0, 10)
      .map(r => [r.name, r.total, r.route.kind, r.route.airport.iata, r.route.km, r.bestMonths]);
    assert.deepEqual(got, expected, JSON.stringify(prefs));
  }
});
