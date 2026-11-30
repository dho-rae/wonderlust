import { MONTHS, VACATION_TYPES, HUBS, REACH_KM, MAX_TOTAL, recommend } from "./planner.js";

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
const SHOW = 12;

const norm = s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, " ").trim().replace(/\s+/g, " ");
const ALIASES = { uk: "United Kingdom", "great britain": "United Kingdom", britain: "United Kingdom",
  england: "United Kingdom", scotland: "United Kingdom", wales: "United Kingdom",
  "northern ireland": "United Kingdom", usa: "United States", us: "United States",
  america: "United States", "united states of america": "United States",
  uae: "United Arab Emirates", holland: "Netherlands", "the netherlands": "Netherlands",
  czechia: "Czech Republic", turkiye: "Turkey", eswatini: "Swaziland", "cabo verde": "Cape Verde",
  vatican: "Holy See", "vatican city": "Holy See", palestine: "Palestine State", korea: "South Korea" };

let destinations = [], countries = {}, chosen = null, wasComplete = false;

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

// Size each fill-in to the words it shows, so the sentences read naturally.
const ruler = document.createElement("canvas").getContext("2d");
function autosize() {
  for (const f of document.querySelectorAll(".fill")) {
    const cs = getComputedStyle(f);
    ruler.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const text = f.tagName === "SELECT" ? (f.selectedOptions[0]?.textContent || "") : (f.value || f.placeholder);
    f.style.width = `calc(${Math.ceil(ruler.measureText(text).width)}px + ${f.tagName === "SELECT" ? 1.3 : 0.6}em)`;
  }
}

function syncQuestions() {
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
  $("hub-note").textContent = country
    ? `You'd fly from ${HUBS[countries[country]]}${reach ? `, and ${$("length").selectedOptions[0].textContent} reaches places up to ${reach.toLocaleString("en-GB")} km away` : ", and anywhere is in reach"}.`
    : typed ? "I can't find that country yet. Keep typing, or pick one from the list." : "";
}

function readPrefs() {
  const country = findCountry($("country").value);
  if (!country) return { missing: "Tell me where you're flying from, and I'll start the story." };
  const first = $("first").value, second = $("second").value;
  if (!first) return { missing: "The ending depends on what you care about most." };
  if (!second) return { missing: "Now, what matters to you second?" };
  return { prefs: { tripLength: $("length").value, hub: countries[country], priorities: [first, second],
    month: $("month").value || null, types: [$("type1").value, $("type2").value],
    budget: $("budget").value, season: $("season").value, language: $("language").value,
    companions: $("companions").value } };
}

function ribbonKind(p) {
  if (p.month) return ["fixed", "your month"];
  if (p.priorities.includes("season")) return [p.season, `best ${p.season} months`];
  return ["pleasant", "pleasant months (15 to 27 °C and fairly dry)"];
}

function postcard(r, p) {
  const d = r.destination;
  const li = el("li", "postcard");
  if (r.name === chosen) li.setAttribute("aria-current", "true");

  const head = el("header");
  head.append(el("h3", null, r.name));
  const stamp = el("button", "stamp", r.name === chosen ? "Chosen" : "Choose");
  stamp.type = "button";
  stamp.addEventListener("click", () => { chosen = r.name; render(); });
  head.append(stamp);

  const chips = el("ul", "chips");
  chips.append(el("li", "mint", DAYS[d.types[0]]), el("li", "mint", DAYS[d.types[1]]));
  chips.append(el("li", "sky", `${r.kmFromHub.toLocaleString("en-GB")} km from ${p.hub}`));
  if (p.priorities.includes("language") && d.languages.includes(p.language)) chips.append(el("li", "sun", `Speaks ${p.language}`));
  chips.append(el("li", "lilac", `${FIT_LABEL[d.fit[p.companions]]} ${WHO[p.companions]}`));

  const match = el("p", "match");
  match.append("Match ", el("b", null, `${Math.round((r.total / MAX_TOTAL) * 100)}%`));

  const [kind, label] = ribbonKind(p);
  const ribbon = el("ol", `ribbon ${kind}`);
  const months = r.bestMonths;
  ribbon.setAttribute("aria-label", months.length ? `${label[0].toUpperCase()}${label.slice(1)}: ${months.join(", ")}` : `No ${label} here`);
  for (const m of MONTHS) {
    const cell = el("li", months.includes(m) ? "on" : null, m[0]);
    cell.title = m;
    cell.setAttribute("aria-hidden", "true");
    ribbon.append(cell);
  }
  li.append(head, chips, match, ribbon);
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
  for (const m of MONTHS) $("month").append(option(m, m));
  fill($("type1"), VACATION_TYPES.map(t => [t, DAYS[t]]));
  fill($("language"), d.languages.map(l => [l, l]), "Spanish");
  $("countries").replaceChildren(...Object.keys(countries).map(n => option(n, "")));
  $("planner").addEventListener("input", () => { chosen = null; render(); });
  $("planner").addEventListener("submit", e => e.preventDefault());
  render();
  document.fonts?.ready.then(autosize);
}

start().catch(() => { $("ending").textContent = "The destination data didn't load. Refresh the page to try again."; });
