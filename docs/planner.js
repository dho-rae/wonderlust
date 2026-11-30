// Wonderlust recommendation rules for the browser.
// A line-for-line port of src/wonderlust/planner.py. tests/web_parity.test.mjs
// checks it against tests/golden_cases.json, which the Python version writes,
// so the two can't drift apart unnoticed.

export const MONTHS = ["January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"];

export const VACATION_TYPES = ["Luxury Escape", "Wellness", "Urban Nightscape",
  "Gastronomy", "Cultural Immersion", "Adventure Tourism", "Nature Retreat"];

export const CRITERIA = ["type", "budget", "season"];
export const BUDGET_MAX_KM = { tight: 5000, moderate: 10000 };
export const HUBS = { BOS: "Boston Logan", LHR: "London Heathrow",
  IST: "Istanbul", SIN: "Singapore Changi" };

const seasonMonths = (d, season) => (season === "hot" ? d.hot : d.cold);
const byMonth = (a, b) => MONTHS.indexOf(a) - MONTHS.indexOf(b);
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

export function validate(p) {
  const [first, second] = p.priorities;
  if (!CRITERIA.includes(first) || !CRITERIA.includes(second)) throw new Error("Pick two priorities.");
  if (first === second) throw new Error("The second priority has to differ from the first.");
  if (p.month != null && !MONTHS.includes(p.month)) throw new Error("Unknown month.");
  if (p.priorities.includes("type")) {
    if (!p.types || p.types.length !== 2 || p.types[0] === p.types[1]) throw new Error("Choose two different vacation types.");
  }
  if (p.priorities.includes("budget")) {
    if (!(p.hub in HUBS)) throw new Error("Choose where you're flying from.");
    if (!(p.budget in BUDGET_MAX_KM)) throw new Error("Choose a budget.");
  }
  if (p.priorities.includes("season") && !["hot", "cold"].includes(p.season)) throw new Error("Choose hot or cold.");
}

export function filterByTypes(dests, first, second) {
  const out = new Map();
  for (const d of dests) {
    const [t1, t2] = d.types;
    if ((t1 === first && t2 === second) || (t1 === second && t2 === first)) {
      out.set(d.name, t1 === first);
    }
  }
  return out;
}

export function filterByBudget(dests, hub, budget, month = null) {
  const limit = BUDGET_MAX_KM[budget];
  return new Set(dests.filter(d => d.km[hub] <= limit &&
    (month == null || d.lowBudget.includes(month))).map(d => d.name));
}

export function filterBySeason(dests, season, month = null) {
  return new Set(dests.filter(d => month == null
    ? seasonMonths(d, season).length > 0
    : seasonMonths(d, season).includes(month)).map(d => d.name));
}

export function suggestMonths(d, p) {
  if (p.month != null) return { months: [p.month], note: null };
  const useSeason = p.priorities.includes("season");
  const useBudget = p.priorities.includes("budget");
  const s = useSeason ? seasonMonths(d, p.season) : null;
  const b = useBudget ? d.lowBudget : null;
  let months, note = null;
  if (s && b) {
    const both = s.filter(m => b.includes(m));
    if (both.length) months = both;
    else { months = s; note = `No low-cost months during its ${p.season} season`; }
  } else if (s) months = s;
  else if (b) months = b;
  else return { months: [], note: null };
  return { months: [...months].sort(byMonth), note };
}

export function recommend(dests, p) {
  validate(p);
  const byName = new Map(dests.map(d => [d.name, d]));
  let typeMatches = null;
  const lists = p.priorities.map(c => {
    if (c === "type") {
      typeMatches = filterByTypes(dests, ...p.types);
      return new Set(typeMatches.keys());
    }
    if (c === "budget") return filterByBudget(dests, p.hub, p.budget, p.month);
    return filterBySeason(dests, p.season, p.month);
  });
  const overlap = [...lists[0]].filter(n => lists[1].has(n));

  const results = overlap.map(name => {
    const d = byName.get(name);
    const { months, note } = suggestMonths(d, p);
    return {
      destination: d,
      name,
      exactTypeOrder: typeMatches ? typeMatches.get(name) : null,
      kmFromHub: p.priorities.includes("budget") ? d.km[p.hub] : null,
      companionFit: p.companions ? d.fit[p.companions] : null,
      suggestedMonths: months,
      note,
    };
  });
  results.sort((a, b) =>
    ((a.exactTypeOrder === false) - (b.exactTypeOrder === false)) ||
    ((a.companionFit || 0) - (b.companionFit || 0)) ||
    ((a.kmFromHub || 0) - (b.kmFromHub || 0)) ||
    cmp(a.name, b.name));
  return results;
}
