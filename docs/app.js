import { MONTHS, VACATION_TYPES, HUBS, BUDGET_MAX_KM, recommend } from "./planner.js";

const $ = id => document.getElementById(id);
const CRITERIA_LABEL = { type: "the kind of trip", budget: "keeping costs down", season: "the weather" };
const FIT_LABEL = { 1: "Great", 2: "Good", 3: "Less suited" };
const COMPANION_WORD = { romance: "couples", family: "families", friends: "friends" };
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

function option(value, text) {
  const o = document.createElement("option");
  o.value = value; o.textContent = text;
  return o;
}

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
    const extra = f.tagName === "SELECT" ? 1.3 : 0.6;
    f.style.width = `calc(${Math.ceil(ruler.measureText(text).width)}px + ${extra}em)`;
  }
}

function syncQuestions() {
  const first = $("first").value;
  $("second-wrap").hidden = !first;
  if (first) {
    fill($("second"), [["", "choose one"], ...Object.entries(CRITERIA_LABEL).filter(([k]) => k !== first)], $("second").value);
  }
  const active = new Set([first, $("second").value].filter(Boolean));
  for (const c of ["type", "budget", "season"]) $(`q-${c}`).hidden = !active.has(c);
  $("q-companions").hidden = active.size < 2;

  const t1 = $("type1").value;
  fill($("type2"), VACATION_TYPES.filter(t => t !== t1).map(t => [t, t.toLowerCase()]), $("type2").value);

  const country = findCountry($("country").value);
  const typed = $("country").value.trim();
  const budget = $("budget").value;
  $("hub-note").textContent = country
    ? `You'd fly from ${HUBS[countries[country]]}. A ${budget} budget covers flights up to ${BUDGET_MAX_KM[budget].toLocaleString("en-GB")} km.`
    : typed ? "I can't find that country yet. Keep typing, or pick one from the list." : "";
}

function readPrefs() {
  const first = $("first").value, second = $("second").value;
  if (!first) return { missing: "The ending depends on what you care about first." };
  if (!second) return { missing: "Now, what matters to you second?" };
  const p = { priorities: [first, second], month: $("month").value || null,
    types: [$("type1").value, $("type2").value], season: $("season").value,
    budget: $("budget").value, hub: null, companions: $("companions").value || null };
  if (p.priorities.includes("budget")) {
    const country = findCountry($("country").value);
    if (!country) return { missing: "Tell me where you're flying from, and I'll finish the story." };
    p.hub = countries[country];
  }
  return { prefs: p };
}

function ribbonKind(prefs) {
  if (prefs.month) return ["fixed", "your month"];
  if (prefs.priorities.includes("season")) return [prefs.season, `best ${prefs.season} months`];
  return ["cheap", "low-cost months"];
}

function postcard(r, prefs) {
  const li = el("li", "postcard");
  if (r.name === chosen) li.setAttribute("aria-current", "true");

  const head = el("header");
  head.append(el("h3", null, r.name));
  const stamp = el("button", "stamp", r.name === chosen ? "Chosen" : "Choose");
  stamp.type = "button";
  stamp.addEventListener("click", () => { chosen = r.name; render(); });
  head.append(stamp);

  const chips = el("ul", "chips");
  for (const t of r.destination.types) chips.append(el("li", "mint", t));
  if (r.kmFromHub != null) chips.append(el("li", "sky", `${r.kmFromHub.toLocaleString("en-GB")} km from ${prefs.hub}`));
  if (r.companionFit != null) chips.append(el("li", "lilac", `${FIT_LABEL[r.companionFit]} for ${COMPANION_WORD[prefs.companions]}`));

  const notes = [];
  if (r.exactTypeOrder === false) notes.push("Your two trip types, the other way round.");
  if (r.note) notes.push(`${r.note}.`);
  const facts = el("p", "facts", notes.join(" "));

  const [kind, label] = ribbonKind(prefs);
  const ribbon = el("ol", `ribbon ${kind}`);
  ribbon.setAttribute("aria-label", `${label[0].toUpperCase()}${label.slice(1)}: ${r.suggestedMonths.join(", ")}`);
  for (const m of MONTHS) {
    const cell = el("li", r.suggestedMonths.includes(m) ? "on" : null, m[0]);
    cell.title = m;
    cell.setAttribute("aria-hidden", "true");
    ribbon.append(cell);
  }

  li.append(head, chips, facts, ribbon);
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

  if (missing) {
    ending.textContent = missing;
    $("shortlist").hidden = true;
    wasComplete = false;
    return;
  }

  let results;
  try { results = recommend(destinations, prefs); }
  catch (e) { ending.textContent = e.message; $("shortlist").hidden = true; return; }

  if (!results.length) {
    ending.textContent = prefs.priorities.includes("type")
      ? "No destination in the collection fits that story. Try swapping one kind of trip, or loosening the other priority."
      : "No destination in the collection fits that story. Try another month, or a moderate budget.";
    $("shortlist").hidden = true;
    return;
  }

  const [, label] = ribbonKind(prefs);
  const count = results.length === 1 ? "one place" : `${results.length} places`;
  ending.replaceChildren(
    "So here's where I'd send you: ", el("b", null, count),
    prefs.month ? ` that work in ${prefs.month}.` : `, with the ${label} marked on each postcard.`);

  for (const r of results.slice(0, SHOW)) $("results").append(postcard(r, prefs));
  if (results.length > SHOW) {
    $("more").textContent = `That's the best ${SHOW} of ${results.length}. Pick a month at the top of the story to narrow it down.`;
    $("more").hidden = false;
  }
  if (chosen && results.some(r => r.name === chosen)) {
    $("chosen").textContent = `So you've settled on ${chosen}. Wonderful choice!`;
    $("chosen").hidden = false;
  }
  $("shortlist").hidden = false;

  // The first time the story is complete, bring the ending into view.
  if (!wasComplete) {
    wasComplete = true;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const box = ending.getBoundingClientRect();
    if (box.bottom > innerHeight - 80) ending.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  }
}

async function start() {
  const [d, c] = await Promise.all([
    fetch("data/destinations.json").then(r => r.json()),
    fetch("data/countries.json").then(r => r.json()),
  ]);
  destinations = d; countries = c;

  for (const m of MONTHS) $("month").append(option(m, m));
  fill($("type1"), VACATION_TYPES.map(t => [t, t.toLowerCase()]));
  $("countries").replaceChildren(...Object.keys(countries).map(n => option(n, "")));

  $("planner").addEventListener("input", () => { chosen = null; render(); });
  $("planner").addEventListener("submit", e => e.preventDefault());
  render();
  document.fonts?.ready.then(autosize);
}

start().catch(() => {
  $("ending").textContent = "The destination data didn't load. Refresh the page to try again.";
});
