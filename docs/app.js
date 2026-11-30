import { MONTHS, VACATION_TYPES, REACH_KM, MAX_TOTAL, recommend } from "./planner.js";

const $ = id => document.getElementById(id);
const PRIORITY_LABEL = { type: "how I spend my days", budget: "keeping costs down",
  season: "the weather", language: "practising a language" };
// The story's words for each vacation type; the data keeps the original names.
const DAYS = { "Luxury Escape": "being pampered", "Wellness": "slowing down",
  "Urban Nightscape": "out after dark", "Gastronomy": "eating my way around",
  "Cultural Immersion": "soaking up the culture", "Adventure Tourism": "chasing adrenaline",
  "Nature Retreat": "out in the wild" };
const FIT_LABEL = { 1: "Great", 2: "Good", 3: "Less suited" };
const WHO = { solo: "on your own", romance: "for couples", family: "for families", friends: "with friends" };
const SHOW = 5;

const norm = s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, " ").trim().replace(/\s+/g, " ");
const ALIASES = { uk: "United Kingdom", "great britain": "United Kingdom", britain: "United Kingdom",
  england: "United Kingdom", scotland: "United Kingdom", wales: "United Kingdom",
  "northern ireland": "United Kingdom", usa: "United States", us: "United States",
  america: "United States", "united states of america": "United States",
  uae: "United Arab Emirates", holland: "Netherlands", "the netherlands": "Netherlands",
  czechia: "Czech Republic", turkiye: "Turkey", eswatini: "Swaziland", "cabo verde": "Cape Verde",
  vatican: "Holy See", "vatican city": "Holy See", palestine: "Palestine State", korea: "South Korea" };

const TYPE_CLASS = { "Luxury Escape": "t-luxury", "Wellness": "t-wellness", "Urban Nightscape": "t-urban",
  "Gastronomy": "t-gastronomy", "Cultural Immersion": "t-culture", "Adventure Tourism": "t-adventure",
  "Nature Retreat": "t-nature" };
const PRICE_WORDS = { "$": "Low day-to-day costs", "$$": "Moderate day-to-day costs", "$$$": "High day-to-day costs" };

let destinations = [], countries = {}, chosen = null, wasComplete = false;
let months = [];   // chosen months, in calendar order

const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};
const option = (value, text) => { const o = document.createElement("option"); o.value = value; o.textContent = text; return o; };
function fill(select, entries, keep) {
  select.replaceChildren(...entries.map(([v, t]) => option(v, t)));
  if (keep && entries.some(([v]) => v === keep)) select.value = keep;
}
function findCountry(text) {
  const key = norm(text);
  if (!key) return null;
  const hit = Object.keys(countries).find(c => norm(c) === key);
  if (hit) return hit;
  return ALIASES[key] in countries ? ALIASES[key] : null;
}

// ---- month picker: one or more months -----------------------------------
function monthWords(list) {
  if (!list.length) return "any month";
  const idx = list.map(m => MONTHS.indexOf(m));
  const run = idx.every((v, i) => i === 0 || v === idx[i - 1] + 1);
  if (run && list.length >= 3) return `${list[0]} to ${list[list.length - 1]}`;
  if (list.length === 1) return list[0];
  return `${list.slice(0, -1).join(", ")} or ${list[list.length - 1]}`;
}
function setPanel(open) {
  $("month-panel").hidden = !open;
  $("month-button").setAttribute("aria-expanded", String(open));
  if (open) $("month-grid").querySelector("button")?.focus();
}
function buildMonthPicker() {
  for (const m of MONTHS) {
    const b = el("button", null, m.slice(0, 3));
    b.type = "button";
    b.setAttribute("aria-pressed", "false");
    b.setAttribute("aria-label", m);
    b.addEventListener("click", () => {
      months = months.includes(m) ? months.filter(x => x !== m) : [...months, m].sort((a, c) => MONTHS.indexOf(a) - MONTHS.indexOf(c));
      b.setAttribute("aria-pressed", String(months.includes(m)));
      chosen = null; render();
    });
    $("month-grid").append(b);
  }
  $("month-button").addEventListener("click", () => setPanel($("month-panel").hidden));
  $("month-done").addEventListener("click", () => { setPanel(false); $("month-button").focus(); });
  $("month-any").addEventListener("click", () => {
    months = [];
    for (const b of $("month-grid").children) b.setAttribute("aria-pressed", "false");
    chosen = null; render();
  });
  document.addEventListener("click", e => { if (!e.target.closest(".picker")) setPanel(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("month-panel").hidden) { setPanel(false); $("month-button").focus(); } });
}

// Size each fill-in to the words it shows, so the sentences read naturally.
const ruler = document.createElement("canvas").getContext("2d");
function autosize() {
  for (const f of document.querySelectorAll(".fill")) {
    const cs = getComputedStyle(f);
    ruler.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const text = f.tagName === "SELECT" ? (f.selectedOptions[0]?.textContent || "")
      : f.tagName === "BUTTON" ? f.textContent : (f.value || f.placeholder);
    f.style.width = `calc(${Math.ceil(ruler.measureText(text).width)}px + ${f.tagName === "INPUT" ? 0.6 : 1.3}em)`;
  }
}

function syncQuestions() {
  $("month-button").textContent = monthWords(months);
  const first = $("first").value;
  $("second-wrap").hidden = !first;
  if (first) fill($("second"), [["", "choose one"], ...Object.entries(PRIORITY_LABEL).filter(([k]) => k !== first)], $("second").value);
  const active = new Set([first, $("second").value].filter(Boolean));
  for (const c of ["type", "budget", "season", "language"]) $(`q-${c}`).hidden = !active.has(c);
  $("q-companions").hidden = active.size < 2;
  const t1 = $("type1").value;
  fill($("type2"), VACATION_TYPES.filter(t => t !== t1).map(t => [t, DAYS[t]]), $("type2").value);

  const country = findCountry($("country").value);
  const typed = $("country").value.trim();
  const reach = REACH_KM[$("length").value];
  let note = "";
  if (country) {
    const o = countries[country];
    note = o.main.iata === o.hub.iata
      ? `You'd fly from ${o.main.name}`
      : `You'd fly from ${o.main.name} for trips nearby, and ${o.hub.name} for long-haul`;
    note += reach ? `. ${$("length").selectedOptions[0].textContent[0].toUpperCase()}${$("length").selectedOptions[0].textContent.slice(1)} reaches places up to ${reach.toLocaleString("en-GB")} km away.` : ". Anywhere is in reach.";
  } else if (typed) {
    note = "I can't find that country yet. Keep typing, or pick one from the list.";
  }
  $("hub-note").textContent = note;
}

function readPrefs() {
  const country = findCountry($("country").value);
  if (!country) return { missing: "Tell me where you're flying from, and I'll start the story." };
  const first = $("first").value, second = $("second").value;
  if (!first) return { missing: "The ending depends on what you care about most." };
  if (!second) return { missing: "Now, what matters to you second?" };
  return { prefs: { tripLength: $("length").value, origin: countries[country], priorities: [first, second],
    months: [...months], types: [$("type1").value, $("type2").value],
    budget: $("budget").value, season: $("season").value, language: $("language").value,
    companions: $("companions").value } };
}

function ribbonKind(p) {
  const mine = p.months.length > 0;
  if (p.priorities.includes("season")) return [p.season, mine ? `${p.season} months among yours` : `${p.season} months`];
  return ["pleasant", `${mine ? "most pleasant of your months" : "most pleasant months"} (15 to 27 °C and fairly dry)`];
}

function postcard(r, p) {
  const d = r.destination;
  const li = el("li", `postcard ${TYPE_CLASS[d.types[0]]}`);
  if (r.name === chosen) li.setAttribute("aria-current", "true");

  const top = el("div", "pc-top");
  const names = el("div");
  names.append(el("h3", null, r.name), el("p", "country", d.country));
  const price = el("p", "price");
  if (d.priceBand) {
    price.setAttribute("aria-label", PRICE_WORDS[d.priceBand]);
    price.title = PRICE_WORDS[d.priceBand];
    price.append(d.priceBand, el("span", "rest", "$".repeat(3 - d.priceBand.length)));
  } else {
    price.title = "No price data for this country";
  }
  top.append(names, price);

  const days = el("ol", "pc-days");
  for (const t of d.types) {
    const words = DAYS[t];
    days.append(el("li", null, `${words[0].toUpperCase()}${words.slice(1)}`));
  }

  const flight = `${r.route.km.toLocaleString("en-GB")} km from ${r.route.airport.iata}`;
  const facts = [r.route.kind === "domestic" ? `Domestic flight, ${flight}.` : `${flight[0].toUpperCase()}${flight.slice(1)}.`];
  const warmth = r.bestMonths.length ? r.bestMonths : (p.months.length ? p.months : MONTHS);
  const avg = warmth.reduce((t, m) => t + d.temp[MONTHS.indexOf(m)], 0) / warmth.length;
  const when = r.bestMonths.length && r.bestMonths.length < 12 ? ` in ${r.bestMonths.length > 3 ? "its best months" : r.bestMonths.map(m => m.slice(0, 3)).join(", ")}` : "";
  facts.push(`Around ${Math.round(avg)} °C${when}.`);
  if (p.priorities.includes("language") && d.languages.includes(p.language)) facts.push(`Speaks ${p.language}.`);
  facts.push(`${FIT_LABEL[d.fit[p.companions]]} ${WHO[p.companions]}.`);

  const [kind, label] = ribbonKind(p);
  const ribbon = el("ol", `ribbon ${kind}`);
  const best = r.bestMonths;
  ribbon.setAttribute("aria-label", best.length ? `${label[0].toUpperCase()}${label.slice(1)}: ${best.join(", ")}` : `None of the ${label}`);
  for (const m of MONTHS) {
    const cell = el("li", best.includes(m) ? "on" : null, m[0]);
    cell.title = m;
    cell.setAttribute("aria-hidden", "true");
    ribbon.append(cell);
  }

  const foot = el("div", "pc-foot");
  const row = el("div", "row");
  const match = el("p", "match");
  match.append("Match ", el("b", null, `${Math.round((r.total / MAX_TOTAL) * 100)}%`));
  const stamp = el("button", "stamp", r.name === chosen ? "Chosen" : "Choose");
  stamp.type = "button";
  stamp.addEventListener("click", () => { chosen = r.name; render(); });
  row.append(match, stamp);
  foot.append(row, ribbon);
  if (p.months.length && !best.length) foot.append(el("p", "note", "Not at its best in your months."));
  else if (p.months.length > 1 && best.length === 1) foot.append(el("p", "note", `Go in ${best[0]}.`));

  li.append(top, days, el("p", "facts", facts.join(" ")), el("span"), foot);
  return li;
}

function render() {
  syncQuestions();
  autosize();
  const { prefs, missing } = readPrefs();
  const ending = $("ending");
  $("results").replaceChildren();
  $("more").hidden = true;
  $("chosen").hidden = true;
  if (missing) { ending.textContent = missing; $("shortlist").hidden = true; wasComplete = false; return; }

  let results;
  try { results = recommend(destinations, prefs); }
  catch (e) { ending.textContent = e.message; $("shortlist").hidden = true; return; }
  if (!results.length) { ending.textContent = "Nowhere in the collection is in reach for a trip that short. Try a week away."; $("shortlist").hidden = true; return; }

  const [, label] = ribbonKind(prefs);
  ending.replaceChildren("So here's where I'd send you. ", el("b", null, `${results.length} places`),
    ` are in reach; these are the best ${Math.min(SHOW, results.length)}, with the ${label} marked on each postcard.`);
  for (const r of results.slice(0, SHOW)) $("results").append(postcard(r, prefs));
  if (chosen && results.slice(0, SHOW).some(r => r.name === chosen)) {
    $("chosen").textContent = `So you've settled on ${chosen}. Wonderful choice!`;
    $("chosen").hidden = false;
  }
  $("shortlist").hidden = false;

  if (!wasComplete) {
    wasComplete = true;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (ending.getBoundingClientRect().bottom > innerHeight - 80) ending.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }
}

async function start() {
  const [d, c] = await Promise.all([
    fetch("data/destinations.json").then(r => r.json()),
    fetch("data/countries.json").then(r => r.json()),
  ]);
  destinations = d.destinations; countries = c;
  buildMonthPicker();
  fill($("type1"), VACATION_TYPES.map(t => [t, DAYS[t]]));
  fill($("language"), d.languages.map(l => [l, l]), "Spanish");
  $("countries").replaceChildren(...Object.keys(countries).map(n => option(n, "")));
  $("planner").addEventListener("input", () => { chosen = null; render(); });
  $("planner").addEventListener("submit", e => e.preventDefault());
  render();
  document.fonts?.ready.then(autosize);
}

start().catch(() => { $("ending").textContent = "The destination data didn't load. Refresh the page to try again."; });
