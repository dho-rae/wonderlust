// Wonderlust v2 rules for the browser: a line-for-line port of
// src/wonderlust/planner.py. tests/web_parity.test.mjs checks it against
// tests/golden_cases.json, which the Python version writes.

export const MONTHS = ["January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"];
export const VACATION_TYPES = ["Luxury Escape", "Wellness", "Urban Nightscape",
  "Gastronomy", "Cultural Immersion", "Adventure Tourism", "Nature Retreat"];
export const CRITERIA = ["type", "budget", "season", "language"];

export const REACH_KM = { weekend: 3000, week: 9000, long: null };
export const HOME_RADIUS_KM = 50;   // places this close to your city are where you already are
const FIRST_WEIGHT = 2, SECOND_WEIGHT = 1, COMPANION_WEIGHT = 1;
export const MAX_TOTAL = FIRST_WEIGHT + SECOND_WEIGHT + COMPANION_WEIGHT;
const TYPE_SCORE = { exact: 1.0, swapped: 0.8, firstOnly: 0.5, secondOnly: 0.35 };
export const BUDGET_DISTANCE_KM = { tight: 5000, moderate: 10000 };
// Busy holiday months make flights dearer (a rule of thumb, as in planner.py).
export const PEAK_MONTHS = { north: ["July", "August", "December"], south: ["December", "January"] };
export const PEAK_FLIGHT_MARKUP = 0.3;
const PRICE_FREE = 20, PRICE_DEAR = 120, UNKNOWN_PRICE_SCORE = 0.5;
const HOT_FROM = 24, MILD_FROM = 15, MILD_TO = 24, COLD_BELOW = 10, HALF = [10, 15];
const WET_MONTH_MM = 200, GOOD_MONTH = 0.75, PLEASANT = [15, 27, 150];
const LANGUAGE_SCORE = [1.0, 0.6];
const FIT_SCORE = { 1: 1.0, 2: 0.6, 3: 0.2 };

export function validate(p) {
  if (!(p.tripLength in REACH_KM)) throw new Error("Choose how long the trip is.");
  if (!p.origin || !p.origin.main || !p.origin.hub) throw new Error("Choose where you're flying from.");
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

// Great-circle distance, rounded to the nearest km (halves round up), as in Python.
export function flightKm(lat1, lon1, lat2, lon2) {
  const r = Math.PI / 180;
  [lat1, lon1, lat2, lon2] = [lat1 * r, lon1 * r, lat2 * r, lon2 * r];
  const h = Math.sin((lat2 - lat1) / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin((lon2 - lon1) / 2) ** 2;
  return Math.floor(2 * 6371 * Math.asin(Math.sqrt(h)) + 0.5);
}

// Domestic or same-continent trips fly from your main airport; the rest from the nearest big hub.
export function route(d, origin) {
  let kind, airport;
  if (d.countryCode === origin.code) [kind, airport] = ["domestic", origin.main];
  else if (d.continent === origin.continent) [kind, airport] = ["continental", origin.main];
  else [kind, airport] = ["long-haul", origin.hub];
  return { kind, airport, km: flightKm(airport.lat, airport.lon, d.lat, d.lon) };
}

// Flight time: about 800 km/h plus half an hour, to the nearest half hour (as in Python).
export const flightHours = km => Math.max(1, Math.floor((km / 800 + 0.5) * 2 + 0.5) / 2);
export function hoursWords(h) {
  const whole = Math.floor(h), half = h % 1 === 0.5;
  if (whole === 1 && !half) return "about 1 hour";
  return `about ${whole}${half ? "½" : ""} hours`;
}

export const nearHome = (d, home) => home != null && flightKm(home[0], home[1], d.lat, d.lon) < HOME_RADIUS_KM;

export const inReach = (r, len) => REACH_KM[len] == null || r.km <= REACH_KM[len];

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

export function peakShare(months, origin) {
  if (!months || !months.length || !origin) return 0.0;
  const peak = PEAK_MONTHS[origin.main.lat >= 0 ? "north" : "south"];
  return months.filter(m => peak.includes(m)).length / months.length;
}

export function budgetScore(d, km, budget, months = [], origin = null) {
  if (budget === "flexible") return 1.0;
  const flightKm = Math.floor(km * (1 + PEAK_FLIGHT_MARKUP * peakShare(months, origin)));
  const distance = Math.max(0.0, 1 - flightKm / BUDGET_DISTANCE_KM[budget]);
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

export function seasonScore(d, season, months) {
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

export function criterionScore(d, c, p, km) {
  if (c === "type") return typeScore(d, p.types[0], p.types[1]);
  if (c === "budget") return budgetScore(d, km, p.budget, p.months, p.origin);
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
    if (nearHome(d, p.home)) continue;
    const trip = route(d, p.origin);
    if (!inReach(trip, p.tripLength)) continue;
    const scores = { [first]: criterionScore(d, first, p, trip.km), [second]: criterionScore(d, second, p, trip.km),
      companions: FIT_SCORE[d.fit[p.companions]] };
    const total = FIRST_WEIGHT * scores[first] + SECOND_WEIGHT * scores[second] + COMPANION_WEIGHT * scores.companions;
    out.push({ destination: d, name: d.name, total: round4(total), scores, route: trip, bestMonths: bestMonths(d, p) });
  }
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  out.sort((a, b) => (b.total - a.total) || (b.bestMonths.length - a.bestMonths.length)
    || (a.route.km - b.route.km) || cmp(a.name, b.name));
  return out;
}
