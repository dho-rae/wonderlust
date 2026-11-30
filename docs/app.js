import { MONTHS, VACATION_TYPES, HUBS, BUDGET_MAX_KM, recommend } from "./planner.js";

const $ = id => document.getElementById(id);
const CRITERIA_LABEL = { type: "the kind of trip", budget: "keeping costs down", season: "the weather" };
const FIT_LABEL = { 1: "a great fit", 2: "a good fit", 3: "less suited" };
const COMPANION_WORD = { romance: "couples", family: "families", friends: "friend groups" };
const SHOW = 12;

const norm = s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, " ").trim().replace(/\s+/g, " ");
const ALIASES = { uk: "United Kingdom", "great britain": "United Kingdom", england: "United Kingdom",
  scotland: "United Kingdom", wales: "United Kingdom", usa: "United States", us: "United States",
  america: "United States", uae: "United Arab Emirates", holland: "Netherlands",
  "the netherlands": "Netherlands", czechia: "Czech Republic", turkiye: "Turkey",
  eswatini: "Swaziland", "cabo verde": "Cape Verde", vatican: "Holy See", palestine: "Palestine State" };

let destinations = [], countries = {}, chosen = null;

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

function syncQuestions() {
  const first = $("first").value;
  $("second-wrap").hidden = !first;
  if (first) {
    const keep = $("second").value;
    fill($("second"), [["", "choose one"], ...Object.entries(CRITERIA_LABEL).filter(([k]) => k !== first)], keep);
  }
  const second = $("second").value;
  const active = new Set([first, second].filter(Boolean));
  for (const c of ["type", "budget", "season"]) $(`q-${c}`).hidden = !active.has(c);
  $("q-companions").hidden = active.size < 2;

  // second vacation type can't repeat the first
  const t1 = $("type1").value;
  fill($("type2"), VACATION_TYPES.filter(t => t !== t1).map(t => [t, t.toLowerCase()]), $("type2").value);

  const country = findCountry($("country").value);
  const typed = $("country").value.trim();
  $("hub-note").textContent = country
    ? `Your nearest hub is ${HUBS[countries[country]]}. A ${$("budget").value} budget covers flights up to ${BUDGET_MAX_KM[$("budget").value].toLocaleString("en-GB")} km.`
    : typed ? "I can't find that country yet. Keep typing or pick one from the list." : "";
}

function readPrefs() {
  const first = $("first").value, second = $("second").value;
  if (!first) return { missing: "Start with what matters most to you." };
  if (!second) return { missing: "Now pick what matters second." };
  const p = { priorities: [first, second], month: $("month").value || null,
    types: [$("type1").value, $("type2").value], season: $("season").value,
    budget: $("budget").value, hub: null, companions: $("companions").value || null };
  if (p.priorities.includes("budget")) {
    const country = findCountry($("country").value);
    if (!country) return { missing: "Tell me which country you're flying from." };
    p.hub = countries[country];
  }
  return { prefs: p };
}

function ribbon(months) {
  const ol = document.createElement("ol");
  ol.className = "ribbon";
  ol.setAttribute("aria-label", months.length ? `Best months: ${months.join(", ")}` : "Any month");
  for (const m of MONTHS) {
    const li = document.createElement("li");
    li.textContent = m[0];
    li.title = m;
    if (months.includes(m)) li.className = "on";
    li.setAttribute("aria-hidden", "true");
    ol.append(li);
  }
  return ol;
}

function facts(r, prefs) {
  const bits = [];
  if (r.kmFromHub != null) bits.push(`${r.kmFromHub.toLocaleString("en-GB")} km from ${prefs.hub}`);
  if (r.companionFit != null) bits.push(`${FIT_LABEL[r.companionFit]} for ${COMPANION_WORD[prefs.companions]}`);
  if (r.exactTypeOrder === false) bits.push("your two trip types, in the other order");
  if (r.note) bits.push(r.note.toLowerCase());
  return bits.map(b => b[0].toUpperCase() + b.slice(1)).join(". ") + (bits.length ? "." : "");
}

// Size each inline control to the text it currently shows, so the sentences read naturally.
const ruler = document.createElement("canvas").getContext("2d");
function autosize() {
  for (const el of document.querySelectorAll(".sentences select, .sentences input")) {
    const cs = getComputedStyle(el);
    ruler.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const text = el.tagName === "SELECT" ? (el.selectedOptions[0]?.textContent || "") : (el.value || el.placeholder);
    const extra = el.tagName === "SELECT" ? 1.25 : 0.6;
    el.style.width = `calc(${Math.ceil(ruler.measureText(text).width)}px + ${extra}em)`;
  }
}

function render() {
  syncQuestions();
  autosize();
  const { prefs, missing } = readPrefs();
  const list = $("results");
  list.replaceChildren();
  $("chosen").hidden = true;
  if (missing) { $("status").textContent = missing; return; }

  let results;
  try { results = recommend(destinations, prefs); }
  catch (e) { $("status").textContent = e.message; return; }

  if (!results.length) {
    $("status").innerHTML = prefs.priorities.includes("type")
      ? "Nothing fits both. No destination pairs those two trip types here, or none fits the other priority. Try swapping one trip type."
      : "Nothing fits both. Try a different month, or a moderate budget.";
    return;
  }

  const when = prefs.month ? ` in ${prefs.month}` : "";
  const extra = results.length > SHOW ? ` Showing the top ${SHOW}; fix a month to narrow it down.` : "";
  $("status").innerHTML = `<strong>${results.length} ${results.length === 1 ? "place fits" : "places fit"}</strong>${when}.` +
    (prefs.month ? "" : " The red months are the best time to go.") + extra;

  for (const r of results.slice(0, SHOW)) {
    const li = document.createElement("li");
    li.className = "result";
    if (r.name === chosen) li.setAttribute("aria-current", "true");

    const head = document.createElement("div");
    const h3 = document.createElement("h3"); h3.textContent = r.name;
    const types = document.createElement("p"); types.className = "types";
    types.textContent = `${r.destination.types[0]} and ${r.destination.types[1].toLowerCase()}`;
    head.append(h3, types);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = r.name === chosen ? "Chosen" : "Choose";
    btn.addEventListener("click", () => {
      chosen = r.name; render();
      $("chosen").textContent = `So you've settled on ${r.name}. Wonderful choice!`;
      $("chosen").hidden = false;
    });

    const f = document.createElement("p"); f.className = "facts"; f.textContent = facts(r, prefs);
    li.append(head, btn);
    if (f.textContent) li.append(f);
    li.append(ribbon(r.suggestedMonths));
    list.append(li);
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
  $("status").textContent = "The destination data didn't load. Refresh the page to try again.";
});
