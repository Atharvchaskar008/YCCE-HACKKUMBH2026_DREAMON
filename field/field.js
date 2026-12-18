import { STRINGS as STR, LANGS, initialLanguage } from "/field/i18n.js";
import { drawGrid } from "/field/map.js";

/**
 * DREAMON Field - the screen for the person who walks the forest.
 *
 * This is NOT a simplified copy of the command centre. The two users ask
 * different questions. A conservation scientist asks "what if"; a beat guard
 * says "this is what I saw, and here is where I am standing".
 *
 * The realisation that shapes the whole thing: the guard is not a consumer of
 * genomics. They are the SOURCE of the occurrence data the habitat model runs
 * on - the GBIF records behind our own grid came from people doing this job.
 * So the primary action is capture, and everything else is secondary.
 *
 * Four screens and no more:
 *   1. Report    - what I found, one tap, works with the radio off
 *   2. Here      - what the science says about where I am standing
 *   3. Watch     - the places on my beat the models flag, as a list
 *   4. Queue     - did my report get through? trust depends on seeing this
 *
 * Every string lives in STR so a translation is a drop-in and no sentence is
 * ever built by joining fragments - a phrase order that works in English
 * frequently does not work in Marathi.
 */

let LANG = initialLanguage();
const t = () => STR[LANG] || STR.en;

const KIND_ICON = {
  pugmark: "\u{1F43E}", carcass: "\u{1F480}", snare: "\u{26D3}",
  conflict: "\u{26A0}", felling: "\u{1FA93}", fire: "\u{1F525}",
  sighting: "\u{1F405}", other: "\u{1F4CD}",
};

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
};

/* ------------------------------------------------------------------ store
 * localStorage, not IndexedDB, for now: a report is a few hundred bytes and
 * the queue is tens of them. The offline worker in the next task can move it
 * without changing anything a user sees.
 */
const STORE_KEY = "dreamon.field.reports";

function loadReports() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY) || "[]");
  } catch { return []; }
}
function saveReports(rows) {
  localStorage.setItem(STORE_KEY, JSON.stringify(rows));
}
function addReport(rec) {
  const rows = loadReports();
  rows.unshift(rec);
  saveReports(rows);
  return rec;
}

/* ---------------------------------------------------------------- the grid
 * Loaded once from the same real CSV the habitat model uses, so the field
 * view and the science cannot disagree about a cell.
 */
let GRID = null;

async function grid() {
  if (GRID) return GRID;
  const res = await fetch("/real_data/habitat/central_india_tiger_climate_elev.csv");
  const text = await res.text();
  const [head, ...lines] = text.trim().split(/\r?\n/);
  const cols = head.split(",");
  GRID = lines.map((l) => {
    const v = l.split(",");
    const o = {};
    cols.forEach((c, i) => { o[c] = v[i]; });
    return {
      lat: parseFloat(o.lat), lon: parseFloat(o.lon),
      hsi: o.hsi_baseline === "" ? null : parseFloat(o.hsi_baseline),
      records: parseInt(o.gbif_tiger_records || "0", 10),
      elev: parseFloat(o.elev_m),
    };
  });
  return GRID;
}

/** Nearest cell, with the distance, so "outside the map" can be detected
 *  rather than silently snapping to an edge cell far away. */
function nearest(cells, lat, lon) {
  let best = null, bestD = Infinity;
  for (const c of cells) {
    const d = Math.hypot(c.lat - lat, (c.lon - lon) * Math.cos(lat * Math.PI / 180));
    if (d < bestD) { bestD = d; best = c; }
  }
  return { cell: best, degrees: bestD };
}

/* ----------------------------------------------------------------- screens */

let VIEW = "report";
let pendingKind = null;

function render() {
  const main = $("main");
  main.replaceChildren();
  $("screen-title").textContent = t().tabs[VIEW] || t().appTitle;
  ({ report: screenReport, here: screenHere,
     watch: screenWatch, queue: screenQueue }[VIEW])(main);
  renderTabs();
  main.focus({ preventScroll: true });
}

function renderTabs() {
  const nav = $("tabs");
  nav.replaceChildren();
  for (const [id, icon] of [["report", "\u{270D}"], ["here", "\u{1F4CD}"],
                            ["watch", "\u{1F441}"], ["queue", "\u{1F4E4}"]]) {
    const b = el("button", "tab");
    b.type = "button";
    b.appendChild(el("span", "ico", icon));
    b.appendChild(el("span", null, t().tabs[id]));
    b.setAttribute("aria-current", String(VIEW === id));
    b.addEventListener("click", () => { VIEW = id; pendingKind = null; render(); });
    nav.appendChild(b);
  }
}

/* --- 1. Report ---------------------------------------------------------- */

function screenReport(main) {
  main.appendChild(el("h1", null, t().reportTitle));
  main.appendChild(el("p", "lede", t().reportLede));

  const grid_ = el("div", "choices");
  for (const [kind, label] of Object.entries(t().kinds)) {
    const b = el("button", "choice");
    b.type = "button";
    b.appendChild(el("span", "ico", KIND_ICON[kind] || "\u{1F4CD}"));
    b.appendChild(el("span", null, label));
    b.setAttribute("aria-pressed", String(pendingKind === kind));
    b.addEventListener("click", () => { pendingKind = kind; render(); });
    grid_.appendChild(b);
  }
  main.appendChild(grid_);

  const note = el("textarea");
  note.id = "note";
  note.rows = 3;
  note.placeholder = t().notePlaceholder;
  note.setAttribute("aria-label", t().addNote);
  note.style.cssText =
    "width:100%;font:inherit;font-size:17px;padding:12px;border:2px solid var(--line);" +
    "border-radius:12px;background:var(--paper);color:var(--ink)";
  main.appendChild(note);

  const status = el("p", "lede");
  status.id = "report-status";
  main.appendChild(status);

  const save = el("button", "btn");
  save.type = "button";
  save.textContent = t().save;
  save.disabled = !pendingKind;
  save.addEventListener("click", () => captureReport(note.value, status, save));
  main.appendChild(save);
}

function captureReport(note, status, button) {
  button.disabled = true;
  status.textContent = t().locating;

  const finish = (coords) => {
    addReport({
      id: `r-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      kind: pendingKind,
      note: (note || "").trim(),
      lat: coords ? Number(coords.latitude.toFixed(5)) : null,
      lon: coords ? Number(coords.longitude.toFixed(5)) : null,
      accuracy_m: coords ? Math.round(coords.accuracy) : null,
      recorded_utc: new Date().toISOString(),
      sent: false,
    });
    pendingKind = null;
    VIEW = "queue";
    render();
  };

  if (!navigator.geolocation) { finish(null); return; }
  navigator.geolocation.getCurrentPosition(
    (pos) => finish(pos.coords),
    () => {
      // A report without a position is still worth far more than no report.
      status.textContent = t().noLocation;
      setTimeout(() => finish(null), 900);
    },
    { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 });
}

/* --- 2. Here ------------------------------------------------------------ */

async function screenHere(main) {
  main.appendChild(el("h1", null, t().hereTitle));
  main.appendChild(el("p", "lede", t().hereLede));
  const host = el("div");
  host.appendChild(el("p", "lede", t().locating));
  main.appendChild(host);

  let coords = null;
  try {
    coords = await new Promise((ok, no) => {
      if (!navigator.geolocation) return no();
      navigator.geolocation.getCurrentPosition((p) => ok(p.coords), no,
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 });
    });
  } catch { /* handled below */ }

  host.replaceChildren();
  if (!coords) {
    host.appendChild(el("p", "empty", t().noLocation));
    return;
  }

  const cells = await grid();
  const { cell, degrees } = nearest(cells, coords.latitude, coords.longitude);

  // Half a cell is 0.15 degrees here; beyond ~1 degree we are plainly
  // outside the mapped landscape and must say so rather than report a
  // suitability from 100 km away.
  if (degrees > 1.0) {
    const c = el("div", "card");
    c.appendChild(el("h3", null, t().outside));
    c.appendChild(el("p", null, t().outsideWhy));
    host.appendChild(c);
    return;
  }

  const card = el("div", "card");
  card.appendChild(el("h3", null, t().suitability));
  if (cell.hsi === null || Number.isNaN(cell.hsi)) {
    // Unknown is never drawn as zero. The whole project rests on this.
    card.appendChild(el("p", null, t().cellUnknownWhy));
    const f = el("span", "flag flag-warn", "? " + t().cellUnknown);
    card.appendChild(f);
  } else {
    const v = el("div", "stat");
    v.appendChild(document.createTextNode(cell.hsi.toFixed(2)));
    v.appendChild(el("span", "unit", " / 1.00"));
    card.appendChild(v);
    const band = cell.hsi >= 0.6 ? ["flag-ok", "\u2713 " + t().bandGood]
               : cell.hsi >= 0.3 ? ["flag-warn", "~ " + t().bandMarginal]
               : ["flag-alert", "! " + t().bandPoor];
    card.appendChild(el("span", `flag ${band[0]}`, band[1]));
  }
  host.appendChild(card);

  // The map answers the question the guard actually has: what is around me,
  // not just what is under my feet.
  const mapCard = el("div", "card");
  const mapHost = el("div");
  mapCard.appendChild(mapHost);
  host.appendChild(mapCard);
  try {
    drawGrid(mapHost, cells, {
      cellDeg: 0.3,
      you: { lat: coords.latitude, lon: coords.longitude },
      labels: { legend: t().mapLegend },
    });
  } catch {
    mapHost.replaceChildren(el("p", "lede", "\u2014"));
  }

  const rec = el("div", "card");
  rec.appendChild(el("h3", null, t().recordsNearby));
  rec.appendChild(el("div", "stat", String(cell.records)));
  rec.appendChild(el("p", null,
    `${coords.latitude.toFixed(4)}, ${coords.longitude.toFixed(4)}` +
    ` \u00b7 \u00b1${Math.round(coords.accuracy)} m \u00b7 cell ` +
    `${cell.lat.toFixed(2)}, ${cell.lon.toFixed(2)}`));
  host.appendChild(rec);
}

/* --- 3. Watch ----------------------------------------------------------- */

async function screenWatch(main) {
  main.appendChild(el("h1", null, t().watchTitle));
  main.appendChild(el("p", "lede", t().watchLede));

  const host = el("div");
  host.appendChild(el("p", "lede", "\u2026"));
  main.appendChild(host);

  const cells = await grid();
  // The places worth walking past: high suitability with no record yet (the
  // model expects animals nobody has reported), and surveyed cells that are
  // poor despite good neighbours.
  const watch = cells
    .filter((c) => c.hsi !== null && !Number.isNaN(c.hsi) && c.hsi >= 0.6)
    .sort((a, b) => (a.records - b.records) || (b.hsi - a.hsi))
    .slice(0, 8);

  host.replaceChildren();
  if (!watch.length) {
    host.appendChild(el("p", "empty", "\u2014"));
    return;
  }
  const ul = el("ul", "rows");
  for (const c of watch) {
    const li = el("li");
    li.appendChild(el("span", "ico", c.records ? "\u{1F43E}" : "\u{1F50D}"));
    const d = el("div");
    d.appendChild(el("div", "what",
      `${c.lat.toFixed(2)}, ${c.lon.toFixed(2)}`));
    d.appendChild(el("div", "when",
      `Suitability ${c.hsi.toFixed(2)} \u00b7 ` +
      (c.records ? `${c.records}` : t().noRecordYet)));
    li.appendChild(d);
    ul.appendChild(li);
  }
  host.appendChild(ul);
}

/* --- 4. Queue ----------------------------------------------------------- */

function screenQueue(main) {
  main.appendChild(el("h1", null, t().queueTitle));
  main.appendChild(el("p", "lede", t().queueLede));

  const rows = loadReports();
  if (!rows.length) {
    main.appendChild(el("p", "empty", t().nothingYet));
    return;
  }

  if (!navigator.onLine) {
    main.appendChild(el("p", "flag flag-warn", "\u26A0 " + t().offline));
  }

  const ul = el("ul", "rows");
  for (const r of rows) {
    const li = el("li");
    li.appendChild(el("span", "ico", KIND_ICON[r.kind] || "\u{1F4CD}"));
    const d = el("div");
    d.appendChild(el("div", "what", t().kinds[r.kind] || r.kind));
    const when = new Date(r.recorded_utc);
    const place = r.lat === null ? "no location"
                : `${r.lat.toFixed(4)}, ${r.lon.toFixed(4)}`;
    d.appendChild(el("div", "when",
      `${when.toLocaleString()} \u00b7 ${place}`));
    if (r.note) d.appendChild(el("div", "when", r.note));
    d.appendChild(el("span", `flag ${r.sent ? "flag-ok" : "flag-warn"}`,
      (r.sent ? "\u2713 " : "\u23F3 ") + (r.sent ? t().sent : t().pending)));
    li.appendChild(d);
    ul.appendChild(li);
  }
  main.appendChild(ul);
}

/* ------------------------------------------------------------------- boot */

function cycleLanguage() {
  const codes = LANGS;
  LANG = codes[(codes.indexOf(LANG) + 1) % codes.length];
  localStorage.setItem("dreamon.field.lang", LANG);
  // Offline is the primary mode, so the worker is registered before anything
// else happens on the page.
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/field/sw.js", { scope: "/field/" })
    .catch(() => { /* the app still works; it just will not open offline */ });
}

document.documentElement.lang = LANG;
  $("lang-btn").textContent = t().code;
  render();
}

document.documentElement.lang = LANG;
$("lang-btn").textContent = t().code;
$("lang-btn").addEventListener("click", cycleLanguage);
window.addEventListener("online", () => { if (VIEW === "queue") render(); });
window.addEventListener("offline", () => { if (VIEW === "queue") render(); });
render();
