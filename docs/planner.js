// Wonderlust v2 rules for the browser: a line-for-line port of
// src/wonderlust/planner.py. tests/web_parity.test.mjs checks it against
// tests/golden_cases.json, which the Python version writes.

export const MONTHS = ["January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"];
export const VACATION_TYPES = ["Luxury Escape", "Wellness", "Urban Nightscape",
  "Gastronomy", "Cultural Immersion", "Adventure Tourism", "Nature Retreat"];
export const CRITERIA = ["type", "budget", "season", "language"];
export const HUBS = { BOS: "Boston Logan", LHR: "London Heathrow", IST: "Istanbul", SIN: "Singapore Changi" };

export const REACH_KM = { weekend: 3000, week: 9000, long: null };
const FIRST_WEIGHT = 2, SECOND_WEIGHT = 1, COMPANION_WEIGHT = 1;
export const MAX_TOTAL = FIRST_WEIGHT + SECOND_WEIGHT + COMPANION_WEIGHT;
const TYPE_SCORE = { exact: 1.0, swapped: 0.8, firstOnly: 0.5, secondOnly: 0.35 };
export const BUDGET_DISTANCE_KM = { tight: 5000, moderate: 10000 };
const PRICE_FREE = 20, PRICE_DEAR = 120, UNKNOWN_PRICE_SCORE = 0.5;
const HOT_FROM = 24, MILD_FROM = 15, MILD_TO = 24, COLD_BELOW = 10, HALF = [10, 15];
const WET_MONTH_MM = 200, GOOD_MONTH = 0.75, PLEASANT = [15, 27, 150];
const LANGUAGE_SCORE = [1.0, 0.6];
const FIT_SCORE = { 1: 1.0, 2: 0.6, 3: 0.2 };

export function validate(p) {
  if (!(p.tripLength in REACH_KM)) throw new Error("Choose how long the trip is.");
  if (!(p.hub in HUBS)) throw new Error("Choose where you're flying from.");
  const [a, b] = p.priorities;
  if (!CRITERIA.includes(a) || !CRITERIA.includes(b)) throw new Error("Pick two priorities.");
  if (a === b) throw new Error("The second priority has to differ from the first.");
  if (!Array.isArray(p.months) || p.months.some(m => !MONTHS.includes(m)) || new Set(p.months).size !== p.months.length) throw new Error("Unknown month.");
  if (p.priorities.includes("type") && (!p.types || p.types[0] === p.types[1])) throw new Error("Choose two different ways to spend your days.");
  if (p.priorities.includes("budget") && !["tight", "moderate", "flexible"].includes(p.budget)) throw new Error("Choose a budget.");
  if (p.priorities.includes("season") && !["hot", "mild", "cold"].includes(p.season)) throw new Error("Choose the weather.");
  if (p.priorities.includes("language") && !p.language) throw new Error("Choose a language.");
  if (!["solo", "romance", "family", "friends"].includes(p.companions)) throw new Error("Choose who's coming.");
}

export const inReach = (d, hub, len) => REACH_KM[len] == null || d.km[hub] <= REACH_KM[len];

export function typeScore(d, first, second) {
  const [t1, t2] = d.types;
  if (t1 === first && t2 === second) return TYPE_SCORE.exact;
  if (t1 === second && t2 === first) return TYPE_SCORE.swapped;
  if (t1 === first || t2 === first) return TYPE_SCORE.firstOnly;
  if (t1 === second || t2 === second) return TYPE_SCORE.secondOnly;
  return 0.0;
}

function priceScore(d) {
  if (d.price == null) return UNKNOWN_PRICE_SCORE;
  return Math.min(1.0, Math.max(0.0, (PRICE_DEAR - d.price) / (PRICE_DEAR - PRICE_FREE)));
}

export function budgetScore(d, hub, budget) {
  if (budget === "flexible") return 1.0;
  const distance = Math.max(0.0, 1 - d.km[hub] / BUDGET_DISTANCE_KM[budget]);
  const both = (distance + priceScore(d)) / 2;
  return budget === "tight" ? both : 0.5 + both / 2;
}

export function monthWeatherScore(d, i, season) {
  const t = d.temp[i], rain = d.rain[i];
  let s;
  if (season === "hot") s = t >= HOT_FROM ? 1.0 : 0.0;
  else if (season === "mild") s = (MILD_FROM <= t && t < MILD_TO) ? 1.0 : (HALF[0] <= t && t < HALF[1]) ? 0.5 : 0.0;
  else s = t < COLD_BELOW ? 1.0 : (HALF[0] <= t && t < HALF[1]) ? 0.5 : 0.0;
  return rain > WET_MONTH_MM ? s / 2 : s;
}

// The chosen months in calendar order; all twelve if none were chosen.
const monthIndexes = months => months.length ? months.map(m => MONTHS.indexOf(m)).sort((a, b) => a - b) : [...Array(12).keys()];

function seasonScore(d, season, months) {
  let best = 0;
  for (const i of monthIndexes(months)) best = Math.max(best, monthWeatherScore(d, i, season));
  return best;
}

export function languageScore(d, language) {
  const i = d.languages.indexOf(language);
  return i >= 0 && i < LANGUAGE_SCORE.length ? LANGUAGE_SCORE[i] : 0.0;
}

export function bestMonths(d, p) {
  const idx = monthIndexes(p.months);
  if (p.priorities.includes("season")) return idx.filter(i => monthWeatherScore(d, i, p.season) >= GOOD_MONTH).map(i => MONTHS[i]);
  const [lo, hi, wet] = PLEASANT;
  return idx.filter(i => lo <= d.temp[i] && d.temp[i] <= hi && d.rain[i] <= wet).map(i => MONTHS[i]);
}

function criterionScore(d, c, p) {
  if (c === "type") return typeScore(d, p.types[0], p.types[1]);
  if (c === "budget") return budgetScore(d, p.hub, p.budget);
  if (c === "season") return seasonScore(d, p.season, p.months);
  return languageScore(d, p.language);
}

// Python's round(x, 4) for the values that arise here.
const round4 = x => Math.round(x * 10000) / 10000;

export function recommend(dests, p) {
  validate(p);
  const [first, second] = p.priorities;
  const out = [];
  for (const d of dests) {
    if (!inReach(d, p.hub, p.tripLength)) continue;
    const scores = { [first]: criterionScore(d, first, p), [second]: criterionScore(d, second, p),
      companions: FIT_SCORE[d.fit[p.companions]] };
    const total = FIRST_WEIGHT * scores[first] + SECOND_WEIGHT * scores[second] + COMPANION_WEIGHT * scores.companions;
    out.push({ destination: d, name: d.name, total: round4(total), scores, kmFromHub: d.km[p.hub], bestMonths: bestMonths(d, p) });
  }
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  out.sort((a, b) => (b.total - a.total) || (b.bestMonths.length - a.bestMonths.length)
    || (a.kmFromHub - b.kmFromHub) || cmp(a.name, b.name));
  return out;
}
