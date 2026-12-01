import { MONTHS, VACATION_TYPES, REACH_KM, MAX_TOTAL, BUDGET_DISTANCE_KM, PEAK_MONTHS, recommend, flightHours, hoursWords, route, inReach, nearHome, criterionScore } from "./planner.js";

const $ = id => document.getElementById(id);
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};
const cap = s => s[0].toUpperCase() + s.slice(1);
const CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;
const TYPE_MS = 55;          // per letter
const DEAL_GAP_MS = 520;     // between postcards landing
const SHOW = 3;

// The story's words for each vacation type; the data keeps the original names.
const DAYS = { "Luxury Escape": "being pampered", "Wellness": "slowing down",
  "Urban Nightscape": "out after dark", "Gastronomy": "eating my way around",
  "Cultural Immersion": "soaking up the culture", "Adventure Tourism": "chasing adrenaline",
  "Nature Retreat": "out in the wild" };
const TYPE_CLASS = { "Luxury Escape": "t-luxury", "Wellness": "t-wellness", "Urban Nightscape": "t-urban",
  "Gastronomy": "t-gastronomy", "Cultural Immersion": "t-culture", "Adventure Tourism": "t-adventure",
  "Nature Retreat": "t-nature" };
const PRIORITY = { type: "how I spend my days", budget: "keeping costs down",
  season: "the weather", language: "practising a language" };
const FIT = { 1: "Great", 2: "Good", 3: "Less suited" };
const WHO = { solo: "on your own", romance: "for couples", family: "for families", friends: "with friends" };
const PRICE_WORDS = { "$": "Low day-to-day costs", "$$": "Moderate day-to-day costs", "$$$": "High day-to-day costs" };

const norm = s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/-/g, " ").trim().replace(/\s+/g, " ");
const ALIASES = { uk: "United Kingdom", "great britain": "United Kingdom", britain: "United Kingdom",
  england: "United Kingdom", scotland: "United Kingdom", wales: "United Kingdom",
  usa: "United States", us: "United States", america: "United States", uae: "United Arab Emirates",
  holland: "Netherlands", czechia: "Czech Republic", turkiye: "Turkey", korea: "South Korea" };

let destinations = [], origins = {}, languages = [];

// ---- what the person has answered (nothing is chosen to begin with) ------
const answers = { months: null, length: null, home: null, homeCountry: null, first: null, second: null,
  type1: null, type2: null, budget: null, season: null, language: null, companions: null };
// Worked out from the city typed: the country it's in, and where exactly.
const home = { country: null, point: null, city: null, choices: null };

function monthWords(list) {
  if (list == null) return null;
  if (!list.length) return "any month";
  const idx = list.map(m => MONTHS.indexOf(m));
  if (list.length >= 3 && idx.every((v, i) => i === 0 || v === idx[i - 1] + 1)) return `${list[0]} to ${list.at(-1)}`;
  if (list.length === 1) return list[0];
  return `${list.slice(0, -1).join(", ")} or ${list.at(-1)}`;
}

// ---- the questions: every blank uses the same picker ----------------------
const FIELDS = {
  months: { ink: "sun", placeholder: "which months?", kind: "months", label: "Travel months", show: monthWords },
  length: { ink: "sky", placeholder: "how long?", label: "Trip length",
    options: () => [["weekend", "a weekend away"], ["week", "a week away"], ["long", "two weeks or more"]] },
  home: { ink: "sky", placeholder: "your city", kind: "text", label: "City you're flying from" },
  homeCountry: { ink: "sky", placeholder: "which country?", kind: "search", label: "Country you're flying from",
    options: () => (home.choices || Object.keys(origins)).map(c => [c, c]), aliases: true },
  first: { ink: "pink", placeholder: "choose one", label: "What matters most",
    options: () => Object.entries(PRIORITY) },
  second: { ink: "pink", placeholder: "choose one", label: "What matters second",
    options: () => Object.entries(PRIORITY).filter(([k]) => k !== answers.first) },
  type1: { ink: "mint", placeholder: "choose", label: "First way to spend your days",
    options: () => VACATION_TYPES.map(t => [t, DAYS[t]]) },
  type2: { ink: "mint", placeholder: "choose", label: "Second way to spend your days",
    options: () => VACATION_TYPES.filter(t => t !== answers.type1).map(t => [t, DAYS[t]]) },
  budget: { ink: "lime", placeholder: "choose", label: "How careful with money",
    options: () => [["tight", "a real bargain"], ["moderate", "good value"]] },
  season: { ink: "coral", placeholder: "choose", label: "Weather",
    options: () => [["hot", "hot"], ["mild", "mild"], ["cold", "cold"]] },
  language: { ink: "peach", placeholder: "choose a language", kind: "search", label: "Language to practise",
    options: () => languages.map(l => [l, l]) },
  companions: { ink: "lilac", placeholder: "with whom?", label: "Who's coming",
    options: () => [["solo", "on my own"], ["romance", "with my partner"], ["family", "with family"], ["friends", "with friends"]] },
};

function shown(key) {
  const f = FIELDS[key], v = answers[key];
  if (f.show) return f.show(v);
  if (v == null) return null;
  return (f.options().find(([k]) => k === v) || [v, v])[1];
}

// ---- the story, line by line --------------------------------------------
const BRANCH = {
  type: { id: "type", parts: ["I'd love to spend my days ", { f: "type1" }, ", and some of them ", { f: "type2" }, "."] },
  budget: { id: "budget", parts: ["I'm after ", { f: "budget" }, "."] },
  season: { id: "season", parts: ["I'd like it ", { f: "season" }, "."] },
  language: { id: "language", parts: ["I'd love to practise my ", { f: "language" }, "."] },
};
function storyLines() {
  const lines = [
    { id: "months", parts: ["I'm travelling in ", { f: "months" }, "."] },
    { id: "trip", parts: ["It's going to be ", { f: "length" }, ", flying from ", { f: "home" },
      ...(needCountry() ? [" in ", { f: "homeCountry" }] : []), "."] },
    { id: "prio", parts: ["Above all I care about ", { f: "first" }, ", and second to that ", { f: "second" }, "."] },
  ];
  if (answers.first) lines.push(BRANCH[answers.first]);
  if (answers.second) lines.push(BRANCH[answers.second]);
  lines.push({ id: "who", parts: ["And I'm going ", { f: "companions" }, "."] });
  return lines;
}

const progress = new Map();   // line id -> { part, char, el }
let typingTimer = null;

function lineEl(line) {
  let p = progress.get(line.id);
  if (!p) {
    p = { part: 0, char: 0, el: el("p"), note: el("p", "aside") };
    p.el.dataset.line = line.id;
    progress.set(line.id, p);
  }
  return p;
}

function syncLines() {
  const lines = storyLines();
  const stuck = stuckAt();
  const ids = new Set(lines.map(l => l.id));
  for (const [id, p] of progress) if (!ids.has(id)) { p.el.remove(); p.note?.remove(); progress.delete(id); }
  const box = $("sentences");
  let ready = true;
  for (const line of lines) {
    const p = lineEl(line);
    if (!ready) { p.el.remove(); p.note?.remove(); continue; }   // waits for the lines before it
    box.append(p.el);                                            // keeps the order
    if (p.note) box.append(p.note);
    if (p.part < line.parts.length || line.id === stuck) ready = false;
  }
  return lines;
}

function tick() {
  typingTimer = null;
  const lines = syncLines();
  document.querySelectorAll(".caret").forEach(c => c.remove());
  for (const line of lines) {
    const p = progress.get(line.id);
    if (p.part >= line.parts.length) {
      if (line.id === stuckAt()) { endOfStory(false, line.id); return; }
      continue;
    }
    const part = line.parts[p.part];
    if (typeof part === "string") {
      let span = p.el.querySelector(`[data-part="${p.part}"]`);
      if (!span) { span = el("span"); span.dataset.part = p.part; p.el.append(span); }
      const step = CALM ? part.length : 1;
      span.textContent = part.slice(0, p.char + step);
      p.char += step;
      if (p.char >= part.length) { p.part++; p.char = 0; }
      p.el.append(el("span", "caret"));
      typingTimer = setTimeout(tick, CALM ? 0 : TYPE_MS);
      if (p.part >= line.parts.length) afterLine();
      return;
    }
    // a blank: show it, and wait until it's filled
    if (!p.el.querySelector(`[data-field="${part.f}"]`)) {
      const prevFocus = document.activeElement?.closest?.(".field");
      const fieldEl = makeField(part.f);
      fieldEl.dataset.part = p.part;
      p.el.append(fieldEl);
      if (prevFocus) p.el.querySelector(`[data-field="${part.f}"] .fill`).focus();
    }
    if (answers[part.f] == null) { endOfStory(false); return; }
    p.part++;
    typingTimer = setTimeout(tick, CALM ? 0 : TYPE_MS);
    if (p.part >= line.parts.length) afterLine();
    return;
  }
  endOfStory(true);
}

function kick() { if (!typingTimer) typingTimer = setTimeout(tick, 0); }

function afterLine() { updateNotes(); }

// ---- the notes under each line: what Wonderlust does with the answer ------
// Each note shows how many places are still a good fit on everything
// answered so far (a score of at least GOOD on every part), so you can
// watch 300 places narrow down. The final ranking still scores every place
// in reach; this is the running count of the ones doing well.
// 60% is where every part turns from "partly" to "good": a good fit for
// couples, a second language spoken there, most of your months suiting.
const GOOD = 0.6;
const LINE_CRITERION = { type: "type", budget: "budget", season: "season", language: "language", who: "companions" };
const countWhere = test => destinations.filter(test).length;

function goodFits(uptoLine) {
  const lines = storyLines();
  const upto = lines.findIndex(l => l.id === uptoLine);
  const criteria = lines.slice(0, upto + 1).map(l => LINE_CRITERION[l.id]).filter(Boolean);
  const o = origins[home.country];
  if (!o || !answers.length) return null;          // not sure where you're starting from yet
  const p = prefs();
  return countWhere(d => {
    if (nearHome(d, home.point)) return false;
    const trip = route(d, o);
    if (!inReach(trip, answers.length)) return false;
    return criteria.every(c => c === "companions"
      ? FIT_SCORE_UI[d.fit[answers.companions]] >= GOOD
      : criterionScore(d, c, p, trip.km) >= GOOD);
  });
}
const FIT_SCORE_UI = { 1: 1, 2: 0.6, 3: 0.2 };

const LINE_INK = { months: "sun", trip: "sky", type: "mint", budget: "lime", season: "coral", language: "peach", who: "lilac" };

function inReachCount() {
  const o = origins[home.country];
  return o && answers.length ? countWhere(d => !nearHome(d, home.point) && inReach(route(d, o), answers.length)) : null;
}

// The small number at the right of a note: places in reach, then good fits left.
function tally(line) {
  if (line === "trip") {
    const n = inReachCount();
    return n == null ? null : [`${n} in reach`, `${n} of ${destinations.length} places in reach`];
  }
  if (!LINE_CRITERION[line]) return null;
  const n = goodFits(line);
  return n == null ? null : [`${n} left`, `${n} good fit${n === 1 ? "" : "s"} left`];
}

// "the United Kingdom", "the Netherlands", but plain "France"
const THE = /^(United|Netherlands|Philippines|Czech|Bahamas|Maldives|Dominican|Gambia|Central African|Democratic|Marshall|Solomon|Comoros|Seychelles)/;
const withThe = name => (THE.test(name) ? `the ${name}` : name);

// The first answered line after which no place is a good fit on everything.
function stuckAt() {
  for (const line of storyLines()) {
    if (!lineComplete(line)) return null;
    if (LINE_CRITERION[line.id] && goodFits(line.id) === 0) return line.id;
  }
  return null;
}
const STUCK_HINT = { type: "how you'd spend your days", budget: "what you're after", season: "the weather",
  language: "the language", who: "who's coming" };

// Flights go by distance, not real fares (there's no free worldwide fare data),
// but the busiest holiday months count against them.
function peakNote(o) {
  if (!o) return "";
  const peak = PEAK_MONTHS[o.main.lat >= 0 ? "north" : "south"];
  const busy = (answers.months || []).filter(m => peak.includes(m));
  if (!answers.months?.length) return "Flights go by distance rather than real fares; pick months to factor in peak-season prices.";
  if (!busy.length) return "Flights go by distance rather than real fares, and your months aren't peak season.";
  return `Flights go by distance rather than real fares, but ${monthWords(busy).replace(" or ", " and ")} ${busy.length > 1 ? "are" : "is"} ` +
    `peak season for flights from ${withThe(home.country)}, so ${busy.length === answers.months.length ? "those flights count" : "flights count partly"} as 30% longer.`;
}

const ORDINAL = ["first", "second", "third"];
function closestNote() {
  const n = goodFits("who");
  if (!n || n >= SHOW) return "";
  const rest = ORDINAL.slice(n, SHOW);
  return ` Only ${n} ${n === 1 ? "place is a good fit" : "places are a good fit"} on everything, so your ${rest.join(" and ")} postcard${rest.length > 1 ? "s are" : " is"} the next closest.`;
}

const WEATHER_NOTE = {
  hot: "Hot means an average of 24 °C or more that month",
  mild: "Mild means an average of 15 to 24 °C that month",
  cold: "Cold means an average under 10 °C that month",
};
const WHO_NOTE = {
  solo: "Going solo favours culture, adventure and lively places over remote or pricey ones.",
  romance: "Fit for couples comes from Rae's own ratings for the original 89 places, and rules based on them for the rest.",
  family: "Fit for families comes from Rae's own ratings for the original 89 places, and rules based on them for the rest.",
  friends: "Fit for friends comes from Rae's own ratings for the original 89 places, and rules based on them for the rest.",
};

const NOTES = {
  months() {
    const m = answers.months;
    return m.length
      ? `I'll check each place's weather in ${monthWords(m).replace(" or ", " and ")}, from its typical temperatures and rainfall.`
      : "I'll work out each place's best months from its typical temperatures and rainfall.";
  },
  trip() {
    const o = origins[home.country];
    if (!o) return "";
    const where = home.city ? `${home.city}, ${home.country}. ` : `${home.country}. `;
    const from = o.main.iata === o.hub.iata ? `You'd fly from ${o.main.name}.`
      : `You'd fly from ${o.main.name} for trips nearby, and ${o.hub.name} for long-haul.`;
    const reach = REACH_KM[answers.length];
    const atHome = destinations.filter(d => nearHome(d, home.point)).map(d => d.name);
    const skip = atHome.length ? ` ${atHome.join(" and ")} ${atHome.length > 1 ? "are" : "is"} home, so ${atHome.length > 1 ? "they're" : "it's"} left out.` : "";
    const span = reach ? `${cap(shown("length"))} means up to ${hoursWords(flightHours(reach)).replace("about ", "about ")} in the air` : "Any distance works";
    return `${where}${from} ${span}.${skip}`;
  },
  prio: () => "Places are ranked on what matters most to you, then what matters second, then who's coming. The number on the right counts the places that are a good fit on everything so far.",
  type() {
    return `Places tagged with both score highest; places with just one of them score partly.`;
  },
  budget() {
    const o = origins[home.country];
    const versus = o?.price ? ` compared with ${withThe(home.country)}` : "";
    const base = answers.budget === "tight"
      ? `Short flights and low everyday prices${versus} (food, transport, places to stay) score highest.`
      : `Flight distance and everyday prices${versus} still count, but gently: a pricier place can still do well.`;
    return `${base} ${peakNote(o)}`;
  },
  season: () => `${WEATHER_NOTE[answers.season]}; very rainy months count half.`,
  language() {
    const main = countWhere(d => d.languages[0] === answers.language);
    const second = countWhere(d => d.languages.indexOf(answers.language) > 0);
    return `${answers.language} is the main language in ${main} place${main === 1 ? "" : "s"}${second ? `, and widely spoken in ${second} more` : ""}.`;
  },
  who: () => `${WHO_NOTE[answers.companions]}${closestNote()}`,
};

function setNote(node, text, line) {
  if (!text) { node.replaceChildren(); return; }
  const parts = [el("span", "note-text", text)];
  const t = tally(line);
  if (t) {
    const n = el("span", `tally ${LINE_INK[line]}`, t[0]);
    n.setAttribute("aria-label", t[1]);
    parts.push(n);
  }
  node.replaceChildren(...parts);
}

function lineComplete(line) {
  return line.parts.every(part => typeof part === "string" || answers[part.f] != null);
}

function updateNotes() {
  for (const line of storyLines()) {
    const p = progress.get(line.id);
    if (!p?.note) continue;
    const typed = p.part >= line.parts.length;
    const rule = NOTES[line.id];
    setNote(p.note, typed && lineComplete(line) && rule && destinations.length ? rule() : "", line.id);
  }
}

// ---- where you're flying from: a city, and its country if that's unclear --
let cities = null;
// A 0 in place of the key list means the city is typed as its own name, lower-cased.
const loadCities = () => (cities ??= fetch("data/cities.json").then(r => r.json())
  .then(list => { for (const c of list) if (c[4] === 0) c[4] = [c[0].toLowerCase()]; return list; }));
const nameOfCode = code => Object.keys(origins).find(n => origins[n].code === code);

function needCountry() {
  return answers.home != null && home.choices != null;
}

// One name in several countries: if the biggest city is this many times bigger
// than the next, it's almost certainly the one meant (as in the Python version).
const CLEAR_WINNER = 10;

async function resolveHome(text) {
  const list = await loadCities();
  const [namePart, countryPart = ""] = text.split(/,(.*)/s);
  const q = norm(namePart).replace(/'/g, "");
  const wanted = countryPart.trim() ? (Object.keys(origins).find(c => norm(c) === norm(countryPart)) || ALIASES[norm(countryPart)]) : null;
  let best = new Map();                         // biggest matching city per country (the list is biggest first)
  for (const c of list) {
    if (!c[4].includes(q)) continue;
    const country = nameOfCode(c[1]);
    if (country && !best.has(country)) best.set(country, { name: c[0], point: [c[2], c[3]], pop: c[5] });
  }
  if (wanted && best.has(wanted)) best = new Map([[wanted, best.get(wanted)]]);
  const sizes = [...best.values()];
  if (sizes.length > 1 && sizes[0].pop >= CLEAR_WINNER * sizes[1].pop) best = new Map([[...best][0]]);
  Object.assign(home, { city: null, point: null, country: null, choices: null, byCountry: null });
  answers.homeCountry = null;
  if (best.size === 1) {
    const [[country, city]] = best;
    Object.assign(home, { country, city: city.name, point: city.point });
  } else if (best.size > 1) {
    home.choices = [...best.keys()];
    home.byCountry = best;
  } else {
    // Not a city I know: it may be a country typed instead; otherwise ask which country.
    const country = wanted || Object.keys(origins).find(c => norm(c) === q) || ALIASES[q];
    if (country && origins[country]) home.country = country;
    else home.choices = Object.keys(origins);
  }
}

function chooseHomeCountry(country) {
  home.country = country;
  const city = home.byCountry?.get(country);
  home.city = city?.name || null;
  home.point = city?.point || null;
}

function rewind(lineId, fieldKey) {
  // Forget what was typed after this blank, so the line can carry on differently.
  const p = progress.get(lineId);
  const field = p?.el.querySelector(`[data-field="${fieldKey}"]`);
  if (!field) return;
  const at = Number(field.dataset.part);
  for (const node of [...p.el.children]) if (Number(node.dataset.part) > at || node.classList.contains("caret")) node.remove();
  p.part = Math.min(p.part, at);
  p.char = 0;
}

// ---- the picker ------------------------------------------------------------
let openField = null;

function makeField(key) {
  const f = FIELDS[key];
  const wrap = el("span", "field");
  wrap.dataset.field = key;
  if (f.kind === "text") {
    const input = el("input", `fill typed ${f.ink} empty`);
    input.type = "text";
    input.placeholder = f.placeholder;
    input.autocomplete = "off";
    input.setAttribute("aria-label", f.label);
    const fit = () => {
      const cs = getComputedStyle(input);
      ruler.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      input.style.width = `calc(${Math.ceil(ruler.measureText(input.value || input.placeholder).width)}px + 0.2em)`;
    };
    input.addEventListener("focus", loadCities);
    input.addEventListener("input", fit);
    let busy = false;
    const commit = async () => {
      const text = input.value.trim();
      if (!text || text === answers.home || busy) return;
      busy = true;
      await resolveHome(text);
      busy = false;
      input.classList.remove("empty");
      rewind("trip", "home");
      choose("home", text);
    };
    input.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); input.blur(); } });
    input.addEventListener("change", commit);
    input.addEventListener("blur", commit);
    wrap.append(input);
    requestAnimationFrame(fit);
    return wrap;
  }
  const btn = el("button", `fill ${f.ink}`);
  btn.type = "button";
  btn.setAttribute("aria-haspopup", "true");
  btn.setAttribute("aria-expanded", "false");
  btn.addEventListener("click", () => (openField === key ? closePanel() : openPanel(key)));
  wrap.append(btn);
  paintField(key, wrap);
  return wrap;
}

const ruler = document.createElement("canvas").getContext("2d");

function paintField(key, wrap = document.querySelector(`[data-field="${key}"]`)) {
  if (!wrap || FIELDS[key].kind === "text") return;
  const f = FIELDS[key], btn = wrap.querySelector(".fill");
  const text = shown(key);
  btn.textContent = text ?? f.placeholder;
  btn.classList.toggle("empty", text == null);
  btn.setAttribute("aria-label", `${f.label}: ${text ?? "not chosen yet"}`);
}

function choose(key, value) {
  answers[key] = value;
  if (key === "homeCountry") chooseHomeCountry(value);
  if (key === "first" && answers.second === value) answers.second = null;
  if (key === "type1" && answers.type2 === value) answers.type2 = null;
  for (const k of Object.keys(FIELDS)) paintField(k);
  updateNotes();
  resultsChanged();
  kick();
}

function openPanel(key) {
  closePanel();
  const f = FIELDS[key];
  const wrap = document.querySelector(`[data-field="${key}"]`);
  const btn = wrap.querySelector(".fill");
  const panel = el("div", `panel ${f.ink}`);
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", f.label);
  const list = el("div", "options");

  if (f.kind === "months") {
    list.classList.add("months");
    for (const m of MONTHS) {
      const b = el("button", null, m.slice(0, 3));
      b.type = "button";
      b.setAttribute("aria-label", m);
      b.setAttribute("aria-pressed", String((answers.months || []).includes(m)));
      b.addEventListener("click", () => {
        const now = answers.months || [];
        const next = now.includes(m) ? now.filter(x => x !== m) : [...now, m];
        b.setAttribute("aria-pressed", String(next.includes(m)));
        choose("months", next.length ? next.sort((a, c) => MONTHS.indexOf(a) - MONTHS.indexOf(c)) : null);
      });
      list.append(b);
    }
    const actions = el("div", "panel-actions");
    const any = el("button", null, "Any month");
    any.type = "button";
    any.addEventListener("click", () => { choose("months", []); closePanel(true); });
    const done = el("button", null, "Done");
    done.type = "button";
    done.addEventListener("click", () => closePanel(true));
    actions.append(any, done);
    panel.append(list, actions);
  } else {
    const all = f.options();
    const fillList = filter => {
      list.replaceChildren();
      const q = filter ? norm(filter) : "";
      const alias = f.aliases && ALIASES[q];
      const rank = ([, label]) => (label === alias || norm(label) === q ? 0 : norm(label).startsWith(q) ? 1 : 2);
      const hits = all.filter(([, label]) => !q || norm(label).includes(q) || label === alias)
        .sort((a, b) => rank(a) - rank(b));
      for (const [value, label] of hits.slice(0, 60)) {
        const b = el("button", null, label);
        b.type = "button";
        b.setAttribute("aria-selected", String(answers[key] === value));
        b.addEventListener("click", () => { choose(key, value); closePanel(true); });
        list.append(b);
      }
      if (!hits.length) list.append(el("p", "hint", "Nothing matches that yet."));
    };
    if (f.kind === "search") {
      const input = el("input");
      input.type = "search";
      input.placeholder = key === "country" ? "Type your country" : "Type a language";
      input.setAttribute("aria-label", f.label);
      input.addEventListener("input", () => fillList(input.value));
      input.addEventListener("keydown", e => { if (e.key === "Enter") list.querySelector("button")?.click(); });
      list.classList.add("scrolling");
      panel.append(input, list);
      fillList("");
      setTimeout(() => input.focus(), 0);
    } else {
      panel.append(list);
      fillList("");
    }
  }
  wrap.append(panel);
  const box = panel.getBoundingClientRect();
  if (box.right > innerWidth - 8) panel.classList.add("right");
  if (box.bottom > innerHeight - 8) panel.scrollIntoView({ block: "nearest", behavior: CALM ? "auto" : "smooth" });
  btn.setAttribute("aria-expanded", "true");
  openField = key;
  if (f.kind !== "search") setTimeout(() => panel.querySelector("button")?.focus(), 0);
}

function closePanel(refocus = false) {
  if (!openField) return;
  const wrap = document.querySelector(`[data-field="${openField}"]`);
  wrap?.querySelector(".panel")?.remove();
  const btn = wrap?.querySelector(".fill");
  btn?.setAttribute("aria-expanded", "false");
  openField = null;
  if (refocus) btn?.focus();
}

document.addEventListener("click", e => { if (openField && !e.target.closest(".field")) closePanel(); });
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (openField) closePanel(true);
  else if (!$("desk").hidden) closeDesk();
});

// ---- the ending and the postcards -----------------------------------------
let results = [], order = [0, 1, 2], dealtOnce = false, endingTyped = false;

function prefs() {
  return { tripLength: answers.length, origin: origins[home.country], home: home.point, priorities: [answers.first, answers.second],
    months: answers.months || [], types: [answers.type1, answers.type2], budget: answers.budget,
    season: answers.season, language: answers.language, companions: answers.companions };
}

function resultsChanged() {
  if (!storyComplete()) return;
  results = recommend(destinations, prefs()).slice(0, SHOW);
  order = results.map((_, i) => i);
  if (!$("desk").hidden) dealCards(false);
}

function storyComplete() {
  return storyLines().every(line => line.parts.every(part => typeof part === "string" || answers[part.f] != null));
}

function endOfStory(done, stuck = null) {
  const ending = $("ending");
  if (stuck) {
    if (!$("desk").hidden) closeDesk();
    if (endingTyped === `stuck:${stuck}`) return;
    endingTyped = `stuck:${stuck}`;
    typeInto(ending, `Nowhere is a good fit on all of that, I'm afraid. Try changing one of your answers above, ` +
      `perhaps ${STUCK_HINT[stuck]}, and I'll keep looking.`, () => {});
    return;
  }
  if (!done) { ending.replaceChildren(); endingTyped = false; return; }
  if (endingTyped && endingTyped !== true) { endingTyped = false; }
  if (!results.length) resultsChanged();
  if (!results.length) { ending.textContent = "Nowhere in the collection is in reach for a trip that short. Try a week away."; return; }
  if (!endingTyped) {
    endingTyped = true;
    typeInto(ending, "So here's where I'd send you.", () => {
      addReopen();
      if (!dealtOnce) openDesk();
    });
  }
}

function typeInto(node, text, then) {
  let i = 0;
  node.replaceChildren();
  const span = el("span");
  node.append(span, el("span", "caret"));
  const step = () => {
    i = CALM ? text.length : i + 1;
    span.textContent = text.slice(0, i);
    if (i < text.length) setTimeout(step, TYPE_MS);
    else { node.querySelector(".caret")?.remove(); then(); }
  };
  step();
}

function addReopen() {
  const ending = $("ending");
  if (ending.querySelector(".reopen")) return;
  const b = el("button", "btn reopen", "See my postcards");
  b.type = "button";
  b.addEventListener("click", openDesk);
  ending.append(" ", b);
}

function openDesk() {
  if (!results.length) return;
  closePanel();
  $("desk").hidden = false;
  document.body.style.overflow = "hidden";
  dealCards(!dealtOnce);
  dealtOnce = true;
  $("next").focus();
}

function closeDesk() {
  $("desk").hidden = true;
  document.body.style.overflow = "";
  $("ending").querySelector(".reopen")?.focus();
}

const SPOTS = [["0px", "0px", "-1.2deg"], ["16px", "12px", "2.6deg"], ["-14px", "22px", "-4deg"]];

function dealCards(animate) {
  const stack = $("stack");
  stack.replaceChildren();
  const p = prefs();
  results.forEach((r, i) => {
    const card = postcard(r, i, p);
    if (animate && !CALM) { card.classList.add("dealt"); card.style.setProperty("--delay", `${(results.length - 1 - i) * DEAL_GAP_MS}ms`); }
    stack.append(card);
  });
  layStack();
}

function layStack() {
  const cards = [...$("stack").children];
  order.forEach((idx, depth) => {
    const card = cards[idx];
    const [x, y, r] = SPOTS[depth] || SPOTS.at(-1);
    card.style.setProperty("--x", x);
    card.style.setProperty("--y", y);
    card.style.setProperty("--r", r);
    card.style.zIndex = String(10 - depth);
    card.classList.toggle("top", depth === 0);
    card.setAttribute("aria-hidden", String(depth !== 0));
  });
  const top = order[0];
  $("counter").textContent = `${top + 1} of ${results.length}`;
}

$("next").addEventListener("click", () => { order.push(order.shift()); layStack(); });
$("prev").addEventListener("click", () => { order.unshift(order.pop()); layStack(); });
$("back").addEventListener("click", closeDesk);
$("again-desk").addEventListener("click", startAgain);

function startAgain() {
  closePanel();
  if (!$("desk").hidden) closeDesk();
  for (const k of Object.keys(answers)) answers[k] = null;
  Object.assign(home, { country: null, point: null, city: null, choices: null, byCountry: null });
  for (const p of progress.values()) { p.el.remove(); p.note?.remove(); }
  progress.clear();
  results = []; order = [0, 1, 2]; dealtOnce = false; endingTyped = false;
  $("ending").replaceChildren();
  window.scrollTo({ top: 0, behavior: CALM ? "auto" : "smooth" });
  $("title").focus?.();
  kick();
}

function ribbonKind(p) {
  const whose = p.months.length > 0 ? "Your months" : "Months";
  const FEEL = { hot: "24 °C or warmer", mild: "15 to 24 °C", cold: "under 10 °C" };
  if (p.priorities.includes("season")) return [p.season, `${whose} that are ${FEEL[p.season]} and not too wet`];
  return ["pleasant", `${whose} that are 15 to 27 °C and fairly dry`];
}

// How it scored: each part of the match, in its line's colour.
const PART_LABEL = { type: "Your days", budget: "Cost", season: "Weather" };
const WHO_LABEL = { solo: "Going solo", romance: "Couples", family: "Family", friends: "Friends" };
const PART_INK = { type: "mint", budget: "lime", season: "coral", language: "peach", companions: "lilac" };

function scoreBreakdown(r, p) {
  const box = el("div", "scores");
  const title = el("p", "scores-title", "How it scored ");
  title.append(el("small", null, "(past the notch is a good fit)"));
  box.append(title);
  const rows = [
    [p.priorities[0], PART_LABEL[p.priorities[0]] || p.language, r.scores[p.priorities[0]], "counts double"],
    [p.priorities[1], PART_LABEL[p.priorities[1]] || p.language, r.scores[p.priorities[1]], ""],
    ["companions", WHO_LABEL[p.companions], r.scores.companions, ""],
  ];
  for (const [key, label, score, extra] of rows) {
    const row = el("div", `score ${PART_INK[key]}`);
    const name = el("span", "score-name", label);
    if (extra) name.append(el("small", null, ` ${extra}`));
    const bar = el("span", "score-bar");
    const fillBar = el("span");
    const pct = Math.floor(score * 100 + 1e-9);   // 59.8% shows as 59%, never as a good-fit 60%
    fillBar.style.width = `${pct}%`;
    bar.append(fillBar);
    row.append(name, bar, el("span", "score-pct", `${pct}%`));
    row.setAttribute("aria-label", `${label}${extra ? `, ${extra}` : ""}: ${pct}%`);
    box.append(row);
  }
  return box;
}

const isGoodFit = r => Object.values(r.scores).every(v => v >= GOOD);

function priceLine(d) {
  const li = el("li", "price-line");
  const homePrice = origins[home.country]?.price;
  if (!d.priceBand) { li.append("No price data for here"); return li; }
  const signs = el("span", "signs");
  signs.append(d.priceBand, el("span", "rest", "$".repeat(3 - d.priceBand.length)));
  let words = PRICE_WORDS[d.priceBand].toLowerCase();
  if (homePrice && d.countryCode !== origins[home.country].code) {
    const ratio = d.price / homePrice;
    words = ratio < 0.9 ? `about ${Math.round((1 - ratio) * 100)}% cheaper than home`
      : ratio > 1.1 ? `about ${Math.round((ratio - 1) * 100)}% pricier than home`
      : "about the same prices as home";
  } else if (d.countryCode === origins[home.country]?.code) {
    words = "home prices";
  }
  li.append(signs, ` ${words}`);
  return li;
}

function postcard(r, i, p) {
  const d = r.destination;
  const li = el("li", "postcard");
  li.setAttribute("aria-label", `Postcard ${i + 1}: ${d.name}, ${d.country}`);
  const face = el("div", "face");

  const message = el("div", "message");
  message.append(el("p", "rank", `Suggestion ${i + 1} of ${results.length}${isGoodFit(r) ? "" : ", the next closest"}`), el("h3", null, d.name),
    el("p", "country", d.country));
  const days = el("ol", "days");
  for (const t of d.types) days.append(el("li", null, cap(DAYS[t])));
  message.append(days);
  const [kind, label] = ribbonKind(p);
  const ribbon = el("ol", `ribbon ${kind}`);
  ribbon.setAttribute("aria-label", r.bestMonths.length ? `${label}: ${r.bestMonths.join(", ")}` : `${label}: none`);
  for (const m of MONTHS) {
    const c = el("li", r.bestMonths.includes(m) ? "on" : null, m[0]);
    c.setAttribute("aria-hidden", "true");
    ribbon.append(c);
  }
  message.append(scoreBreakdown(r, p), ribbon, el("p", "ribbon-key", r.bestMonths.length ? label : `${label}: none, sadly`));

  const address = el("div", "address");
  const stampRow = el("div", "stamp-row");
  const stamp = el("div", `stamp ${TYPE_CLASS[d.types[0]]}`);
  const art = el("div", "stamp-art");
  const price = el("span", "stamp-price");
  if (d.priceBand) {
    price.append(d.priceBand, el("span", "rest", "$".repeat(3 - d.priceBand.length)));
    price.title = PRICE_WORDS[d.priceBand];
    price.setAttribute("aria-label", PRICE_WORDS[d.priceBand]);
  }
  art.append(el("span", "stamp-name", d.country), el("span", "stamp-code", d.countryCode), price);
  stamp.append(art);
  const postmark = el("div", "postmark");
  postmark.append(el("b", null, `${Math.round((r.total / MAX_TOTAL) * 100)}%`), "match");
  postmark.setAttribute("aria-label", `${Math.round((r.total / MAX_TOTAL) * 100)}% match`);
  stampRow.append(postmark, stamp);

  const lines = el("ul", "lines");
  const flight = `${hoursWords(flightHours(r.route.km))} from ${r.route.airport.iata}`;
  const warm = r.bestMonths.length ? r.bestMonths : (p.months.length ? p.months : MONTHS);
  const avg = Math.round(warm.reduce((t, m) => t + d.temp[MONTHS.indexOf(m)], 0) / warm.length);
  const when = r.bestMonths.length && r.bestMonths.length <= 3 ? ` in ${r.bestMonths.map(m => m.slice(0, 3)).join(", ")}` : "";
  const facts = [r.route.kind === "domestic" ? `Domestic flight, ${flight}` : `${cap(flight)} by air`,
    `Around ${avg} °C${when}`, `${FIT[d.fit[p.companions]]} ${WHO[p.companions]}`];
  if (p.priorities.includes("language") && d.languages.includes(p.language)) facts.push(`Speaks ${p.language}`);
  lines.append(priceLine(d));
  while (facts.length < 4) facts.push(" ");
  for (const f of facts) lines.append(el("li", null, f));
  address.append(stampRow, lines);

  face.append(message, el("span", "rule"), address);
  li.append(face);
  return li;
}

// ---- start -------------------------------------------------------------------
async function start() {
  const [d, c] = await Promise.all([
    fetch("data/destinations.json").then(r => r.json()),
    fetch("data/countries.json").then(r => r.json()),
  ]);
  destinations = d.destinations; languages = d.languages; origins = c;
  kick();
}

start().catch(() => { $("ending").textContent = "The destination data didn't load. Refresh the page to try again."; });
