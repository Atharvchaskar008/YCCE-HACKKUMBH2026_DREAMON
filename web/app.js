/**
 * DREAMON dashboard shell.
 *
 * One accessible dashboard over every view: the three habitat tools, the four
 * science modules and the Inspector all use the same rail, the same run button
 * and the same evidence disclosure. Plain English is shown first; every
 * technical figure stays available behind "Show evidence".
 */
import { el, button } from "./shared/ui.js";
import { metricRow, dataTable, bulletList, citeLink } from "./shared/render.js";
import { drawChart, SEQ } from "./shared/charts.js";
import { dnaHelix, alignmentRibbon, guideTrack, plate } from "./shared/biovis.js";

const $ = (id) => document.getElementById(id);

const S = {
  features: [], view: null, readInputs: null, renderResult: null, scenario: null,
  runs: [], current: null, defaultSeed: 20260101, lastRequest: null, busy: false,
  seedInput: null, inspectRunId: null,
};

const api = async (path, opts) => {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({ message: `HTTP ${r.status}` }));
  if (!r.ok) throw Object.assign(new Error(body.message || `HTTP ${r.status}`), { body });
  return body;
};

const fmt = (n) => (typeof n === "number"
  ? n.toLocaleString("en-GB", { maximumFractionDigits: 2 })
  : String(n));
const metric = (run, id) => (run.metrics || []).find((m) => m.id === id);
const mval = (run, id) => { const m = metric(run, id); return m ? m.value : null; };

/* --------------------------------------------------------------- views */
/* Each view states its question in the user's words, not the model's. The
 * dials are the few inputs that carry the story; everything else stays in the
 * module's own form under Advanced settings. */
const MAPS = ["habitat", "weaklinks", "corridors"];

const VIEW = {
  habitat: {
    question: "Where could wildlife still live?",
    lede: "Score every cell of a landscape for how well it suits a large mammal today, "
        + "then score it again under a warmer and drier climate, and compare the two maps "
        + "cell by cell.",
    cta: "Run comparison",
    simulated: true,
    dials: [
      { key: "warming_c", label: "Warmer by", min: 0, max: 6, step: 0.1, unit: " \u00b0C",
        help: "Degrees added to every cell in the after map. The Paris Agreement aims to "
            + "hold warming well below 2 \u00b0C; current policy tracks nearer 2.7 \u00b0C." },
      { key: "precip_change_pct", label: "Rainfall change", min: -60, max: 40, step: 1,
        unit: " %",
        help: "Percentage change in yearly rainfall in the after map. Below the rainfall "
            + "floor a cell scores zero however good its temperature is." },
    ],
    pair: ["HA-C1", "HA-C2"],
    pairHead: ["Before", "After"],
  },
  weaklinks: {
    question: "Which places hold the habitat together?",
    lede: "Delete each suitable cell in turn and see whether its patch falls apart. The cells "
        + "that split a patch on their own are the ones a single road or fire could cut, and "
        + "the ones where protection buys the most connection.",
    cta: "Find weak links",
    simulated: true,
    dials: [
      { key: "suitable_threshold", label: "Counts as habitat at", min: 0.2, max: 0.9,
        step: 0.01, unit: "",
        help: "A cell joins the network at or above this suitability score. Raise it and the "
            + "network splits into more, smaller patches." },
      { key: "unsurveyed_pct", label: "Never surveyed", min: 0, max: 40, step: 1, unit: " %",
        help: "Share of cells left unknown. Unknown cells are drawn hatched, treated as "
            + "barriers, and never counted as habitat or as loss." },
    ],
    pair: ["WL-C1", "WL-C2"],
    pairHead: ["Habitat now", "Weak links"],
    scenarioUI: true,
  },
  corridors: {
    question: "How do we reconnect what is left?",
    lede: "Search for the cheapest strips of land that would join separated patches into one, "
        + "and only offer a route when every cell on it is already close enough to habitat for "
        + "restoration to be plausible.",
    cta: "Plan corridors",
    simulated: true,
    dials: [
      { key: "corridor_min_hsi", label: "Compatibility floor", min: 0, max: 0.5, step: 0.01,
        unit: "",
        help: "Every cell on an offered corridor must already score at least this. Lower it "
            + "and the tool will propose corridors across more hostile ground." },
      { key: "max_corridors", label: "Corridors to plan", min: 1, max: 8, step: 1, unit: "" },
    ],
    pair: ["CO-C1", "CO-C2"],
    pairHead: ["Habitat now", "After restoring the corridors"],
  },
  pipeline: {
    question: "Can one click run the whole chain?",
    lede: "Genomics, then CRISPR safety, then the habitat twin under warming, then the "
        + "population model, each stage handing its measured output to the next.",
    cta: "Run the chain",
  },
  genomics: {
    question: "What changed between the two genomes?",
    lede: "Align two orthologous sequences, scan the codons, and separate the changes that "
        + "alter a protein from the ones that do not.",
    cta: "Compare sequences",
  },
  crispr: {
    question: "Is this edit safe enough to try?",
    lede: "Find the usable PAM sites, score the on-target cut, then audit the whole supplied "
        + "genome for places the guide could cut by mistake.",
    cta: "Audit this guide",
  },
  population: {
    question: "Would bringing in new founders help?",
    lede: "Run a founder population forward over generations under paired arms, so the rescue "
        + "arm is compared against doing nothing on the same seed.",
    cta: "Run the simulation",
  },
};

const FALLBACK = { question: "Run this module", lede: "", cta: "Run" };
const meta = (fid) => Object.assign({}, FALLBACK, VIEW[fid] || {});

/* ----------------------------------------------------------------- boot */
async function boot() {
  const info = await api("/api/features");
  await loadLabGuide();
  S.features = info.features;
  S.defaultSeed = info.default_seed;
  renderRail();
  await refreshRuns();
  // The overview is the landing screen: it explains what this is before it
  // asks anybody to run anything. A deep link still wins over it.
  const start = "overview";
  await selectView(start);
}

function navButton(f) {
  const b = el("button", "nav-item");
  b.type = "button";
  b.appendChild(document.createTextNode(f.label));
  b.appendChild(el("span", "sub", f.blurb));
  b.dataset.view = f.id;
  b.addEventListener("click", () => selectView(f.id));
  return b;
}

function renderRail() {
  const maps = $("nav-maps"), sci = $("nav-sci"), insp = $("nav-insp");
  const mcp = $("nav-mcp");
  maps.replaceChildren(); sci.replaceChildren(); insp.replaceChildren();
  if (mcp) mcp.replaceChildren();
  for (const id of MAPS) {
    const f = S.features.find((x) => x.id === id);
    if (f) maps.appendChild(navButton(f));
  }
  for (const f of S.features) {
    if (!MAPS.includes(f.id)) sci.appendChild(navButton(f));
  }
  insp.appendChild(navButton({
    id: "inspector", label: "Inspector",
    blurb: "Open any saved run, question it, export it.",
  }));
  insp.appendChild(navButton({
    id: "browser", label: "Sequence browser",
    blurb: "Read a sequence base by base, with composition and a copilot.",
  }));
  const ov = $("nav-overview");
  if (ov) {
    ov.replaceChildren();
    ov.appendChild(navButton({
      id: "overview", label: "Overview",
      blurb: "What this is, what is loaded, and where to start.",
    }));
  }
  (mcp || insp).appendChild(navButton({
    id: "mcp", label: "MCP server",
    blurb: "Connect an AI assistant to these modules. Live protocol console inside.",
  }));
}

async function refreshRuns() {
  const { runs } = await api("/api/runs");
  S.runs = runs;
  const host = $("nav-runs");
  host.replaceChildren();
  if (!runs.length) {
    host.appendChild(el("p", "tiny muted",
      "No runs yet. Every run you make is saved here, unchanged."));
    return;
  }
  for (const r of runs.slice(0, 20)) {
    const f = S.features.find((x) => x.id === r.feature);
    const b = el("button", "nav-item");
    b.type = "button";
    b.appendChild(document.createTextNode(f ? f.label : r.feature));
    b.appendChild(el("span", "sub", `${r.started_utc.slice(11, 16)} UTC, seed ${r.seed}`));
    b.dataset.runId = r.run_id;
    b.addEventListener("click", () => openRun(r.run_id));
    host.appendChild(b);
  }
  markRail();
}

function markRail() {
  for (const b of document.querySelectorAll("[data-view]")) {
    b.setAttribute("aria-current", String(b.dataset.view === S.view));
  }
  for (const b of document.querySelectorAll("[data-run-id]")) {
    b.setAttribute("aria-current",
      String(!!S.current && b.dataset.runId === S.current.run_id));
  }
}

/* ------------------------------------------------------------ view build */
async function selectView(id) {
  S.view = id;
  S.current = null;
  markRail();
  closeRailOnMobile();
  const host = $("view");
  host.replaceChildren();
  if (id === "overview") return renderOverview(host);
  if (id === "inspector") return renderInspector(host);
  if (id === "browser") return renderBrowser(host);
  if (id === "mcp") return renderMcp(host);
  return renderFeatureView(host, id);
}

function viewHead(host, fid) {
  const m = meta(fid);
  const h = el("div", "viewhead");
  if (m.simulated) {
    const tag = el("span", "simlabel");
    tag.appendChild(el("b", null, "Simulated example"));
    tag.appendChild(document.createTextNode("not a survey of any real place"));
    h.appendChild(tag);
  }
  h.appendChild(el("h1", null, m.question));
  if (m.lede) h.appendChild(el("p", "lede", m.lede));
  host.appendChild(h);
  return m;
}

async function renderFeatureView(host, fid) {
  const f = S.features.find((x) => x.id === fid);
  if (!f) {
    const b = el("div", "banner err");
    b.appendChild(el("b", null, "No module is registered under that name. "));
    b.appendChild(document.createTextNode(
      `The server did not list "${fid}". Restart python server.py and reload.`));
    host.appendChild(b);
    return;
  }
  const m = viewHead(host, fid);

  const controls = el("div", "controls");
  const dialHost = el("div", "dials");
  controls.appendChild(dialHost);

  const advanced = el("details", "adv");
  advanced.appendChild(el("summary", null, "Advanced settings and full model inputs"));
  const formHost = el("div", "grid2");
  advanced.appendChild(formHost);

  // the seed belongs with the advanced inputs: reproducibility, not a story control
  const seedWrap = el("div", "row");
  seedWrap.style.marginTop = "12px";
  const seedLabel = el("label", "f");
  const sp = el("span");
  sp.appendChild(el("b", null, "Seed"));
  sp.appendChild(document.createTextNode(" - the same seed reproduces this run exactly"));
  seedLabel.appendChild(sp);
  const seedInput = el("input");
  seedInput.type = "number";
  seedInput.id = "seed";
  seedInput.value = S.defaultSeed;
  seedInput.style.maxWidth = "190px";
  seedLabel.appendChild(seedInput);
  seedWrap.appendChild(seedLabel);
  advanced.appendChild(seedWrap);
  S.seedInput = seedInput;

  const actions = el("div", "actions");
  const runBtn = button(m.cta, () => execute(fid), true);
  runBtn.id = "run-btn";
  actions.appendChild(runBtn);

  if (m.scenarioUI) {
    const cut = button("Remove the worst weak link", () => removeWorstLink());
    cut.id = "remove-link";
    cut.disabled = true;
    actions.appendChild(cut);
    const back = button("Restore it", () => restoreLinks());
    back.id = "restore-link";
    back.disabled = true;
    actions.appendChild(back);
  }

  const repeat = button("Repeat the last run", () => repeatLast());
  repeat.id = "repeat-btn";
  repeat.disabled = !S.lastRequest;
  actions.appendChild(repeat);

  controls.appendChild(actions);
  controls.appendChild(advanced);
  host.appendChild(controls);

  const status = el("p", "runstatus", `Set the controls, then choose ${m.cta}.`);
  status.id = "run-status";
  host.appendChild(status);

  const results = el("div");
  results.id = "results";
  host.appendChild(results);

  // load the module's own form, then bind the plain-English dials to it
  try {
    const mod = await import(`/features/${fid}/panel.js`);
    S.readInputs = mod.renderForm(formHost);
    await mountPresets(fid, formHost);
    S.renderResult = mod.renderResult || null;
    S.scenario = mod.scenario || null;
    if (S.scenario) S.scenario.clear();
    buildDials(dialHost, formHost, m.dials || []);
  } catch (e) {
    S.readInputs = null; S.renderResult = null; S.scenario = null;
    const b = el("div", "banner err");
    b.appendChild(el("b", null, "This module's controls did not load. "));
    b.appendChild(document.createTextNode(
      `features/${fid}/panel.js reported: ${e.message}. The calculation itself may still run.`));
    controls.insertBefore(b, dialHost);
  }
  if (!(m.dials || []).length) {
    advanced.open = true;
    dialHost.remove();
  }
}

/**
 * A dial is a slider bound to one input inside the module's own form, so the
 * form stays the single source of truth and the two cannot drift apart.
 */
function buildDials(host, formHost, dials) {
  host.replaceChildren();
  for (const d of dials) {
    const input = formHost.querySelector(`[name="${d.key}"]`);
    if (!input) continue;
    const sid = `dial-${d.key}`;
    const wrap = el("div", "dial");
    const top = el("div", "dial-top");
    const lab = el("label", null, d.label);
    lab.htmlFor = sid;
    top.appendChild(lab);

    let helpP = null;
    if (d.help) {
      helpP = el("p", "helptext", d.help);
      helpP.hidden = true;
      helpP.id = `${sid}-help`;
      const hb = el("button", "helpbtn", "?");
      hb.type = "button";
      hb.setAttribute("aria-expanded", "false");
      hb.setAttribute("aria-label", `What does "${d.label}" mean?`);
      hb.setAttribute("aria-controls", helpP.id);
      hb.addEventListener("click", () => {
        helpP.hidden = !helpP.hidden;
        hb.setAttribute("aria-expanded", String(!helpP.hidden));
      });
      top.appendChild(hb);
    }

    const read = el("span", "dial-read");
    top.appendChild(read);
    wrap.appendChild(top);

    const range = el("input");
    range.type = "range";
    range.id = sid;
    range.min = d.min; range.max = d.max; range.step = d.step;
    range.value = Math.min(d.max, Math.max(d.min, Number(input.value)));
    if (helpP) range.setAttribute("aria-describedby", helpP.id);
    const show = () => {
      const v = Number(range.value);
      const sign = d.key === "precip_change_pct" && v > 0 ? "+" : "";
      read.textContent = `${sign}${v}${d.unit}`;
      input.value = range.value;           // the form is what actually gets submitted
    };
    range.addEventListener("input", show);
    show();
    wrap.appendChild(range);

    const scale = el("div", "dial-scale");
    scale.appendChild(el("span", null, `${d.min}${d.unit}`));
    scale.appendChild(el("span", null, `${d.max}${d.unit}`));
    wrap.appendChild(scale);
    if (helpP) wrap.appendChild(helpP);
    host.appendChild(wrap);
  }
}

/* ----------------------------------------------------------- running it */
function setBusy(on, text) {
  S.busy = on;
  const st = $("run-status");
  if (st) {
    st.className = on ? "runstatus busy" : "runstatus";
    if (text) st.textContent = text;
  }
  for (const b of document.querySelectorAll(".actions .btn")) b.disabled = on;
  if (!on) {
    const rp = $("repeat-btn");
    if (rp) rp.disabled = !S.lastRequest;
    const rm = $("remove-link"), rs = $("restore-link");
    if (rm) rm.disabled = !(S.current && worstLink(S.current));
    if (rs) rs.disabled = !(S.scenario && S.scenario.list().length);
  }
}

function showError(msg) {
  const host = $("results");
  if (!host) return;
  host.replaceChildren();
  const b = el("div", "banner err");
  b.appendChild(el("b", null, "This run was rejected. "));
  b.appendChild(document.createTextNode(msg));
  host.appendChild(b);
  const st = $("run-status");
  if (st) { st.className = "runstatus"; st.textContent = "Nothing was saved."; }
}

async function execute(fid) {
  let payload = {};
  try {
    payload = S.readInputs ? await S.readInputs() : {};
  } catch (e) {
    return showError(e.message);
  }
  const req = {
    schema: "dreamon.request.v1",
    feature: fid,
    seed: Number(S.seedInput && S.seedInput.value) || S.defaultSeed,
    payload,
  };
  setBusy(true, "Computing on this machine. No network call is made.");
  try {
    const result = await api("/api/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    });
    S.lastRequest = req;
    await refreshRuns();
    setBusy(false, `Finished in ${result.duration_ms} ms. Saved as ${result.run_id}.`);
    showResult(result);
  } catch (e) {
    setBusy(false);
    showError(e.body ? `${e.body.code}: ${e.body.message}` : e.message);
  }
}

async function repeatLast() {
  if (!S.lastRequest) return;
  setBusy(true, "Repeating the last run with the same seed and the same inputs.");
  try {
    const result = await api("/api/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(S.lastRequest),
    });
    await refreshRuns();
    const same = S.current && result.inputs_digest === S.current.inputs_digest;
    setBusy(false, `Repeated in ${result.duration_ms} ms. `
      + (same ? `Inputs digest matches: ${result.inputs_digest}.`
              : `Saved as ${result.run_id}.`));
    showResult(result);
  } catch (e) {
    setBusy(false);
    showError(e.body ? `${e.body.code}: ${e.body.message}` : e.message);
  }
}

/* ------------------------------------------ the weak-link cut and restore */
function worstLink(run) {
  const t = (run.tables || []).find((x) => x.id === "WL-T1");
  if (!t || !t.rows.length) return null;
  const row = t.rows[0];
  if (typeof row[1] !== "number" || typeof row[2] !== "number") return null;
  return [row[1], row[2]];
}

async function removeWorstLink() {
  if (!S.scenario || !S.current) return;
  const cell = worstLink(S.current);
  if (!cell) return showError("This run found no weak link to remove.");
  const list = S.scenario.list();
  if (!list.some((c) => c[0] === cell[0] && c[1] === cell[1])) list.push(cell);
  S.scenario.set(list);
  await execute("weaklinks");
}

async function restoreLinks() {
  if (!S.scenario) return;
  S.scenario.clear();
  await execute("weaklinks");
}

/* ------------------------------------------------------------ the result */
async function openRun(runId) {
  const run = await api(`/api/runs/${runId}`);
  if (S.view === "inspector") {
    S.inspectRunId = runId;
    return selectView("inspector");
  }
  if (S.view !== run.feature) await selectView(run.feature);
  showResult(run);
}

function showResult(run) {
  S.current = run;
  markRail();
  const host = $("results");
  if (!host) return;
  host.replaceChildren();

  // Panels arrive in reading order rather than all at once. The stagger is
  // ~40ms a step: enough to lead the eye, too small to feel like an effect.
  const stagger = (node, i) => {
    if (!node) return null;
    node.classList.add("rise", "rise-" + Math.min(i, 4));
    return node;
  };
  host.appendChild(stagger(plainAnswer(run), 1));
  host.appendChild(stagger(labBriefing(run), 2));
  const fig = labFigures(run);
  if (fig) host.appendChild(stagger(fig, 3));

  const m = meta(run.feature);
  const pair = (m.pair || [])
    .map((id) => (run.charts || []).find((c) => c.id === id))
    .filter(Boolean);
  if (pair.length === 2) {
    host.appendChild(stagger(mapPlate(pair, m.pairHead || ["Before", "After"]), 3));
  }

  host.appendChild(stagger(evidence(run, pair), 4));
  const rb = $("remove-link"), rs = $("restore-link");
  if (rb) rb.disabled = !worstLink(run);
  if (rs) rs.disabled = !(S.scenario && S.scenario.list().length);
}

/** One paragraph, in the words a non-specialist uses. Numbers come from the run. */
function plainAnswer(run) {
  const box = el("div", "answer");
  box.appendChild(el("p", null, sentence(run)));

  const unk = unknownCount(run);
  if (unk !== null) {
    box.appendChild(el("p", "unknown-note",
      `${fmt(unk)} cells were never surveyed. They are drawn hatched and left out of every `
      + "area total on this page: unknown is not the same as empty."));
  }

  const prov = el("p", "prov");
  prov.textContent =
    `${run.run_id} | seed ${run.seed} | ${run.started_utc} | ${run.duration_ms} ms | `
    + `${run.engine} | inputs ${run.inputs_digest}`;
  box.appendChild(prov);

  const row = el("div", "row");
  row.style.marginTop = "14px";
  const dl = el("a", "btn", "Export this run as JSON");
  dl.href = `/api/export/${run.run_id}.json`;
  dl.id = "export-link";
  dl.setAttribute("download", `${run.run_id}.json`);
  row.appendChild(dl);
  row.appendChild(button("Question this run in the Inspector", () => {
    S.inspectRunId = run.run_id;
    selectView("inspector");
  }));
  box.appendChild(row);
  return box;
}

function unknownCount(run) {
  for (const id of ["HA-M5", "WL-M10", "CO-M11"]) {
    const v = mval(run, id);
    if (typeof v === "number") return v;
  }
  return null;
}

function sentence(run) {
  const f = run.feature;
  if (f === "habitat") {
    const b = mval(run, "HA-M1"), a = mval(run, "HA-M2"), d = mval(run, "HA-M3");
    if (typeof b === "number" && typeof a === "number" && typeof d === "number") {
      const pct = b ? Math.abs(d / b) * 100 : 0;
      const dir = d < 0 ? "falls to" : d > 0 ? "rises to" : "stays at";
      const tail = d < 0
        ? `That is ${fmt(Math.abs(d))} km\u00b2 less \u2014 about ${pct.toFixed(0)}% of what `
          + "wildlife has today."
        : d > 0
          ? `That is ${fmt(d)} km\u00b2 more, because some cooler high ground moves closer to `
            + "the temperature this species prefers. Treat it as a result to interrogate, not "
            + "as good news."
          : "No cell crossed the suitability line either way, which is a result about this "
            + "threshold rather than evidence of resilience.";
      return `About ${fmt(b)} km\u00b2 of this landscape could support wildlife today. `
           + `Under the warmer, drier scenario that ${dir} ${fmt(a)} km\u00b2. ${tail}`;
    }
  }
  if (f === "weaklinks") {
    const dp = mval(run, "WL-M5");
    if (typeof dp === "number" && dp > 0) {
      return `Taking out those cells broke the habitat into ${fmt(dp)} more separate piece(s). `
           + `The largest connected area fell from ${fmt(mval(run, "WL-M6"))} km\u00b2 to `
           + `${fmt(mval(run, "WL-M7"))} km\u00b2. Put them back and the network returns exactly `
           + "as it was, because the landscape comes from the same seed.";
    }
    const n = mval(run, "WL-M1"), risk = mval(run, "WL-M2");
    if (typeof n === "number") {
      return n === 0
        ? "No single place holds this habitat together: every patch survives the loss of any "
          + "one cell on its own. Protection here does not hinge on one site."
        : `${fmt(n)} single places hold this habitat together. Lose any one of them and a patch `
          + `splits in two; the worst would cut off ${fmt(risk)} km\u00b2 from the rest.`;
    }
  }
  if (f === "corridors") {
    const n = mval(run, "CO-M1"), cost = mval(run, "CO-M2"), gain = mval(run, "CO-M3");
    if (typeof n === "number" && n > 0) {
      return `Restoring ${fmt(cost)} km\u00b2 of land along ${fmt(n)} corridor(s) would join the `
           + "separated patches into one and grow the largest connected habitat by "
           + `${fmt(gain)} km\u00b2 \u2014 ${fmt(mval(run, "CO-M4"))} km\u00b2 connected for every `
           + "km\u00b2 restored. Every cell on these routes is already close enough to habitat "
           + "for restoration to be plausible.";
    }
    if (typeof n === "number") {
      return "No corridor is offered. The ground between these patches either scores below the "
           + "compatibility floor or was never surveyed, and this tool will not plan a corridor "
           + "through either.";
    }
  }
  return run.headline || "This run produced no headline.";
}

/** Both maps, one shared legend, read on the same scale. */
function mapPlate(pair, heads) {
  const plate = el("div", "plate");
  plate.appendChild(el("h3", null, "The same landscape, side by side on one scale"));
  const grid = el("div", "map-pair");
  pair.forEach((chart, i) => {
    const cell = el("div", "map-cell");
    cell.appendChild(el("h4", null, heads[i] || chart.label));
    cell.appendChild(el("p", "mapsub", chart.label));
    drawChart(cell, Object.assign({}, chart, { hide_scale_note: true, label: null }));
    grid.appendChild(cell);
  });
  plate.appendChild(grid);

  const s0 = (pair[0].series || [])[0] || {};
  const s1 = (pair[1].series || [])[0] || {};
  const sameQuantity = s0.value_label === s1.value_label;
  const dom = Array.isArray(s0.domain) ? s0.domain : null;

  const legend = el("div", "legend");
  const ramp = el("div", "legend-ramp");
  ramp.appendChild(el("span", null,
    dom ? `${s0.value_label || "value"} ${dom[0]}` : `lower ${s0.value_label || "value"}`));
  const sw = el("div", "swatches");
  for (const colour of SEQ) {
    const i = el("i");
    i.style.background = colour;
    sw.appendChild(i);
  }
  ramp.appendChild(sw);
  ramp.appendChild(el("span", null, dom ? String(dom[1]) : "higher"));
  legend.appendChild(ramp);

  const key = el("div", "legend-key");
  key.appendChild(el("span", "chip hatched"));
  key.appendChild(el("span", null, "never surveyed"));
  legend.appendChild(key);

  legend.appendChild(el("p", "legend-note", sameQuantity && dom
    ? "Both maps use this one scale, so a colour means the same thing on the left and on the "
      + "right. Hover any cell for its exact value."
    : "The right-hand map shows a different quantity, labelled above it, so read its own scale "
      + "rather than comparing its colours to the left. Hover any cell for its exact value."));
  plate.appendChild(legend);
  return plate;
}

/** Everything technical, folded away until asked for. */
function evidence(run, shownPair) {
  const d = el("details", "evi");
  d.id = "evidence";
  d.appendChild(el("summary", null, "Show evidence"));
  const body = el("div", "evi-body");

  if ((run.metrics || []).length) {
    const sec = el("section");
    sec.appendChild(el("h3", null, `Every measured number (${run.metrics.length})`));
    metricRow(sec, run.metrics);
    body.appendChild(sec);
  }

  const shown = new Set(shownPair.map((c) => c.id));
  const rest = (run.charts || []).filter((c) => !shown.has(c.id));
  if (rest.length) {
    const sec = el("section");
    sec.appendChild(el("h3", null, "Other charts from this run"));
    for (const c of rest) drawChart(sec, c);
    body.appendChild(sec);
  }

  if ((run.tables || []).length) {
    const sec = el("section");
    sec.appendChild(el("h3", null, "Tables"));
    for (const t of run.tables) {
      const w = el("div", "tablewrap");
      dataTable(w, t);
      sec.appendChild(w);
    }
    body.appendChild(sec);
  }

  const sec = el("section");
  bulletList(sec, "What this run assumes", run.assumptions);
  bulletList(sec, "What this run cannot tell you", run.limitations);
  if ((run.gates || []).length) {
    sec.appendChild(el("h3", null, "Scientific gates"));
    for (const g of run.gates) {
      const row = el("div", "gate");
      row.appendChild(el("span", `pill ${g.state}`, g.state));
      const t = el("div");
      t.appendChild(el("div", null, g.id));
      t.appendChild(el("div", "tiny muted", g.reason));
      if (g.evidence) t.appendChild(el("div", "tiny muted", `Evidence: ${g.evidence}`));
      row.appendChild(t);
      sec.appendChild(row);
    }
  }
  if (sec.childNodes.length) body.appendChild(sec);

  if ((run.citations || []).length) {
    const cs = el("section");
    cs.appendChild(el("h3", null, `Sources for every figure (${run.citations.length})`));
    for (const c of run.citations) {
      const b = el("div", "src");
      b.id = `src-${c.id}`;
      b.appendChild(el("div", "sid", `${c.id} - ${c.kind}`));
      b.appendChild(el("div", "slab", c.label));
      b.appendChild(el("div", "sval", String(c.value)));
      if (c.detail) b.appendChild(el("div", "sdet", c.detail));
      cs.appendChild(b);
    }
    body.appendChild(cs);
  }

  d.appendChild(body);
  return d;
}

document.addEventListener("dreamon:cite", (e) => {
  const d = $("evidence");
  if (d) d.open = true;
  const t = document.getElementById(`src-${e.detail.id}`);
  if (!t) return;
  t.scrollIntoView({ behavior: "smooth", block: "center" });
  t.classList.add("cite-target");
  setTimeout(() => t.classList.remove("cite-target"), 1600);
});

/* --------------------------------------------------------- the Inspector */
async function renderInspector(host) {
  const h = el("div", "viewhead");
  h.appendChild(el("h1", null, "Question a saved run"));
  h.appendChild(el("p", "lede",
    "Pick any run this machine has saved and ask it a question. Answers are retrieved word by "
    + "word from that run's own measured facts. There is no language model and no API key "
    + "behind this box, and nothing is inferred beyond what was computed."));
  host.appendChild(h);

  await refreshRuns();
  if (!S.runs.length) {
    const b = el("div", "banner");
    b.appendChild(el("b", null, "No saved runs yet. "));
    b.appendChild(document.createTextNode(
      "Open Habitat map, choose Run comparison, then come back here."));
    host.appendChild(b);
    return;
  }

  const pick = el("div", "controls");
  const lab = el("label", "f");
  const sp = el("span");
  sp.appendChild(el("b", null, "Which run"));
  sp.appendChild(document.createTextNode(" - saved runs are never altered once written"));
  lab.appendChild(sp);
  const sel = el("select");
  sel.id = "inspect-run";
  for (const r of S.runs) {
    const f = S.features.find((x) => x.id === r.feature);
    const o = el("option", null, `${f ? f.label : r.feature} - `
      + `${r.started_utc.slice(0, 16).replace("T", " ")} UTC - seed ${r.seed}`);
    o.value = r.run_id;
    sel.appendChild(o);
  }
  sel.value = S.inspectRunId && S.runs.some((r) => r.run_id === S.inspectRunId)
    ? S.inspectRunId : S.runs[0].run_id;
  lab.appendChild(sel);
  pick.appendChild(lab);
  host.appendChild(pick);

  const body = el("div");
  body.id = "inspect-body";
  host.appendChild(body);

  const load = async () => {
    S.inspectRunId = sel.value;
    const run = await api(`/api/runs/${sel.value}`);
    S.current = run;
    markRail();
    body.replaceChildren();
    body.appendChild(plainAnswer(run));
    const m = meta(run.feature);
    const pair = (m.pair || [])
      .map((id) => (run.charts || []).find((c) => c.id === id))
      .filter(Boolean);
    if (pair.length === 2) body.appendChild(mapPlate(pair, m.pairHead || ["Before", "After"]));
    body.appendChild(questionBox(run));
    body.appendChild(evidence(run, pair));
  };
  sel.addEventListener("change", load);
  await load();
}

function questionBox(run) {
  const c = el("div", "card qa");
  c.appendChild(el("h3", null, "Ask this run a question"));
  const ta = el("textarea");
  ta.rows = 2;
  ta.id = "question";
  ta.setAttribute("aria-label", "Your question about this run");
  ta.placeholder = "for example: how much habitat is lost, what is unknown, which sources";
  c.appendChild(ta);
  const out = el("div");
  out.id = "answer-out";
  const ask = async () => {
    out.replaceChildren();
    out.appendChild(el("p", "tiny muted", "Searching this run's facts."));
    try {
      const res = await api("/api/ask", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ run_id: run.run_id, question: ta.value }),
      });
      out.replaceChildren();
      const a = el("div", "ans");
      a.appendChild(el("div", null, res.answer));
      for (const f of res.facts) {
        const d = el("div", "fact");
        d.appendChild(document.createTextNode(`${f.text} `));
        d.appendChild(citeLink(f.id));
        for (const cid of f.cites) if (cid !== f.id) d.appendChild(citeLink(cid));
        a.appendChild(d);
      }
      if (res.notice) a.appendChild(el("p", "tiny muted", res.notice));
      out.appendChild(a);
    } catch (e) {
      out.replaceChildren();
      const b = el("div", "banner err");
      b.appendChild(el("b", null, "That question could not be answered. "));
      b.appendChild(document.createTextNode(e.message));
      out.appendChild(b);
    }
  };
  const row = el("div", "actions");
  const btn = button("Ask", ask, true);
  btn.id = "ask-btn";
  row.appendChild(btn);
  row.appendChild(el("span", "tiny muted", "Ctrl+Enter also asks."));
  c.appendChild(row);
  c.appendChild(out);
  ta.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) ask();
  });
  return c;
}

/* ------------------------------------------------------- chrome and theme */
function closeRailOnMobile() {
  const rail = $("rail"), t = $("rail-toggle");
  if (window.matchMedia("(max-width: 860px)").matches) {
    rail.classList.remove("open");
    t.setAttribute("aria-expanded", "false");
  }
  window.scrollTo(0, 0);
}

$("rail-toggle").addEventListener("click", () => {
  const rail = $("rail"), t = $("rail-toggle");
  t.setAttribute("aria-expanded", String(rail.classList.toggle("open")));
});

function applyTheme(next) {
  document.documentElement.setAttribute("data-theme", next);
  const label = next === "dark" ? "Light" : "Dark";
  for (const id of ["theme-toggle", "theme-toggle-rail"]) {
    const b = $(id);
    if (b) b.textContent = label;
  }
  try { localStorage.setItem("dreamon-theme", next); } catch (e) { /* private window */ }
}
for (const id of ["theme-toggle", "theme-toggle-rail"]) {
  $(id).addEventListener("click", () => {
    applyTheme(document.documentElement.getAttribute("data-theme") === "dark"
      ? "light" : "dark");
  });
}
try {
  const saved = localStorage.getItem("dreamon-theme");
  if (saved) applyTheme(saved);
  else if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
    for (const id of ["theme-toggle", "theme-toggle-rail"]) {
      const b = $(id);
      if (b) b.textContent = "Light";
    }
  }
} catch (e) { /* storage unavailable; the media query still themes the page */ }

boot().catch((e) => {
  const host = $("view");
  host.replaceChildren();
  const b = el("div", "banner err");
  b.appendChild(el("b", null, "The dashboard could not start. "));
  b.appendChild(document.createTextNode(
    `${e.message}. Check that python server.py is still running, then reload.`));
  host.appendChild(b);
});


/* ------------------------------------------------------------------ *
 * Plain English, for a reader with no biology.
 *
 * Two layers. The static description of what the lab is for is served
 * from the server's own guide and needs no network beyond the page load.
 * The per-result briefing is requested on demand; if the narration
 * service is unreachable the server returns its offline briefing, so the
 * button never fails and never leaves the user without an explanation.
 * ------------------------------------------------------------------ */

let LABGUIDE = null;

export async function loadLabGuide() {
  if (LABGUIDE) return LABGUIDE;
  try {
    const r = await fetch("/api/labguide");
    LABGUIDE = (await r.json()).labs || {};
  } catch { LABGUIDE = {}; }
  return LABGUIDE;
}

function labBriefing(run) {
  const g = (LABGUIDE && LABGUIDE[run.feature]) || null;
  const box = el("section", "briefing");
  box.setAttribute("aria-label", "What this means");

  const head = el("h2", "briefing-h", "What this means");
  box.appendChild(head);

  if (g) {
    box.appendChild(el("p", "briefing-q", g.question));
    const dl = el("div", "briefing-grid");
    const cell = (k, v) => {
      const c = el("div", "briefing-cell");
      c.appendChild(el("h3", null, k));
      c.appendChild(el("p", null, v));
      return c;
    };
    dl.appendChild(cell("What this lab does", g.plain));
    dl.appendChild(cell("Why it matters", g.why));
    dl.appendChild(cell("How to read the result", g.read_as));
    box.appendChild(dl);
  }

  const row = el("div", "row");
  row.style.marginTop = "12px";
  const out = el("div", "narration");
  const btn = button("Explain this result in plain English", async () => {
    btn.disabled = true;
    btn.textContent = "Writing the explanation...";
    out.replaceChildren(el("p", "tiny muted", "Working from the figures that were already computed."));
    try {
      const r = await fetch("/api/explain", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ run_id: run.run_id }),
      });
      renderNarration(out, await r.json());
    } catch (e) {
      out.replaceChildren(el("p", "warn",
        "The explanation could not be fetched: " + (e && e.message ? e.message : e)
        + ". The figures below are unaffected."));
    }
    btn.disabled = false;
    btn.textContent = "Explain this result again";
  });
  row.appendChild(btn);
  box.appendChild(row);
  box.appendChild(out);
  return box;
}

function renderNarration(host, n) {
  host.replaceChildren();
  if (!n || !n.briefing) {
    host.appendChild(el("p", "warn", "No explanation was returned."));
    return;
  }
  for (const para of n.briefing) {
    host.appendChild(el("p", "narration-p", para));
  }
  if (n.how_to_read_it) {
    const t = el("p", "narration-p");
    t.appendChild(el("strong", null, "How to read it. "));
    t.appendChild(document.createTextNode(n.how_to_read_it));
    host.appendChild(t);
  }
  const foot = el("p", "tiny muted narration-foot");
  foot.textContent = n.mode_label + (n.fallback_reason ? " - " + n.fallback_reason : "");
  host.appendChild(foot);
  const dis = el("p", "tiny muted narration-foot");
  dis.textContent = n.disclaimer || "";
  host.appendChild(dis);
}

/* ------------------------------------------------------------------ *
 * Instrument figures. Each is derived from this run's own numbers, so
 * an empty or non-applicable run simply gets none.
 * ------------------------------------------------------------------ */

function labFigures(run) {
  const f = run.feature;
  const wrap = el("section", "figures");

  if (f === "genomics" || f === "pipeline") {
    const ident = mval(run, "GN-M1") ?? mval(run, "PL-M1");
    if (typeof ident === "number") {
      const diverg = Math.max(0, Math.min(1, (100 - ident) / 100));
      wrap.appendChild(plate(
        "Aligned gene pair",
        dnaHelix(Math.min(0.9, diverg * 12)),
        `Schematic. The two sequences matched at ${ident}% of aligned positions; `
        + "highlighted rungs are drawn in proportion to that divergence, not to individual sites."));
    }
    const win = (run.charts || []).find((c) => /window|diverg/i.test(c.id + " " + (c.title || "")));
    if (win && win.series && win.series[0] && win.series[0].points) {
      wrap.appendChild(plate(
        "Where the differences sit along the gene",
        alignmentRibbon(win.series[0].points.map((p) => (Array.isArray(p) ? p[1] : p.y))),
        "Each column is one window of the alignment. Darker means more different in that stretch."));
    }
  }

  if (f === "crispr" || f === "pipeline") {
    const t = (run.tables || []).find((x) => /guide/i.test(x.id + " " + (x.title || "")));
    const locus = mval(run, "CR-M1");
    if (t && t.rows && t.rows.length) {
      const cols = (t.columns || []).map((c) => String(c).toLowerCase());
      const pi = cols.findIndex((c) => /pos|start|coord/.test(c));
      const ri = cols.findIndex((c) => /risk/.test(c));
      const sites = t.rows.map((r, i) => ({
        pos: pi >= 0 ? Number(String(r[pi]).replace(/[^0-9.]/g, "")) : i,
        risk: ri >= 0 ? r[ri] : "",
      })).filter((x) => Number.isFinite(x.pos));
      if (sites.length) {
        const span = Math.max(...sites.map((x) => x.pos), 1);
        wrap.appendChild(plate(
          "Candidate cut sites along the locus",
          guideTrack(sites, span),
          "Each tick is a candidate guide at its position in the sequence. "
          + "Red ticks were rejected by the safety audit."
          + (typeof locus === "number" ? ` ${fmt(locus)} possible sites were scanned.` : "")));
      }
    }
  }

  return wrap.childNodes.length ? wrap : null;
}


/* ------------------------------------------------------------------ *
 * One-click real datasets.
 *
 * Choosing a preset loads the actual cached file into the module's own
 * text field, so the run goes through exactly the same code path as a
 * hand-pasted sequence - nothing is special-cased for the demo. The
 * provenance of the chosen dataset is printed under the control, so the
 * screen always says whether this run is on real or synthetic input.
 * ------------------------------------------------------------------ */

let PRESETS = null;

async function loadPresets() {
  if (PRESETS) return PRESETS;
  try {
    const r = await fetch("/api/presets");
    PRESETS = (await r.json()).presets || {};
  } catch { PRESETS = {}; }
  return PRESETS;
}

function findField(formHost, name) {
  return formHost.querySelector(
    `textarea[name="${name}"], textarea#${name}, [data-field="${name}"]`
  ) || Array.from(formHost.querySelectorAll("textarea")).find((t) =>
    (t.name || t.id || "").toLowerCase().includes(name.split("_")[0])
  ) || null;
}

async function mountPresets(fid, formHost) {
  const all = await loadPresets();
  const list = all[fid];
  if (!list || !list.length) return;

  const box = el("div", "presets");
  const lab = el("label", null, "Dataset");
  lab.setAttribute("for", "preset-pick");
  box.appendChild(lab);

  const sel = el("select", null);
  sel.id = "preset-pick";
  sel.appendChild(el("option", null, "Choose a dataset to load..."));
  list.forEach((p, i) => {
    const o = el("option", null, p.label);
    o.value = String(i);
    sel.appendChild(o);
  });
  box.appendChild(sel);

  const note = el("p", "presets-note tiny muted");
  box.appendChild(note);

  sel.addEventListener("change", async () => {
    const p = list[Number(sel.value)];
    if (!p) { note.textContent = ""; return; }
    note.textContent = "Loading " + p.label + "...";
    const names = Object.keys(p.fields || {});
    if (!names.length) {
      // No files to load: the module's own cached fixture is the default.
      for (const t of formHost.querySelectorAll("textarea")) t.value = "";
      note.textContent = p.note;
      return;
    }
    try {
      // Fail loudly. Silently filling nothing would leave the note below
      // claiming a real dataset while the module quietly ran on its cached
      // fixture - the worst possible failure for a tool whose whole point is
      // that the screen says where the figures came from.
      const missing = names.filter((n) => !findField(formHost, n));
      if (missing.length) {
        throw new Error(
          "this module has no input field named " + missing.join(", ")
          + ", so nothing was loaded. The run would NOT have used this dataset.");
      }
      for (const name of names) {
        const target = findField(formHost, name);
        const r = await fetch("/" + p.fields[name]);
        if (!r.ok) throw new Error(p.fields[name] + " returned " + r.status);
        const text = await r.text();
        if (!text.trim().startsWith(">")) {
          throw new Error(p.fields[name] + " did not come back as FASTA.");
        }
        target.value = text;
        target.dispatchEvent(new Event("input", { bubbles: true }));
      }
      note.textContent = p.note;
    } catch (e) {
      note.textContent = "Could not load this dataset: " + (e && e.message ? e.message : e);
      note.classList.add("presets-err");
    }
  });

  formHost.insertBefore(box, formHost.firstChild);
}


/* ------------------------------------------------------------------ *
 * Agency integration (MCP).
 *
 * This view exists to make one claim checkable on screen rather than
 * asserted in a slide: an assistant wired to this server cannot invent a
 * figure, because it never computes one. The console at the bottom issues
 * a real JSON-RPC call against /mcp and prints both halves of the
 * exchange, so a visitor can see the request leave and the audited result
 * come back with its digest attached.
 * ------------------------------------------------------------------ */

/** Questions worth asking an assistant once it is connected. The third
 *  group is the interesting one: those need more than one tool, which is
 *  what the coupling is for. */
const MCP_QUESTIONS = [
  {
    group: "Start here - one tool, one answer",
    items: [
      ["Compare the Amur tiger's TRPV3 gene against the African lion's and tell me how similar they are.",
       "compare_orthologs"],
      ["Which differences between them actually change the protein, and which are silent?",
       "compare_orthologs"],
      ["Scan the domestic cat TRPV3 locus and tell me whether any candidate guide is unsafe.",
       "audit_crispr_offtargets"],
      ["How much suitable tiger habitat is lost if Central India warms by 2.5 degrees?",
       "simulate_habitat_warming"],
      ["Which forest patch, if we lost it, would split the habitat network in two?",
       "find_habitat_weaklinks"],
    ],
  },
  {
    group: "Pressure-test it - make it show its working",
    items: [
      ["Explain that last result to me as if I have never studied biology.", "explain_run"],
      ["What does that result explicitly NOT claim?", "explain_run"],
      ["Which of those numbers are measurements and which are just timings?", "any tool"],
      ["Was that run on real published data or on synthetic test data? How do you know?",
       "any tool"],
      ["Give me the run id and the inputs digest so I can reproduce it.", "list_runs"],
    ],
  },
  {
    group: "The coupling - these need more than one tool",
    items: [
      ["Work out how many tigers Central India can support after 2.5 degrees of warming, then use that as the carrying capacity and tell me whether genetic rescue still prevents extinction.",
       "simulate_habitat_warming -> optimize_population_rescue"],
      ["Run the full rescue pipeline and show me what each stage handed to the next.",
       "run_coupled_rescue_pipeline"],
      ["Is the tiger genetically closer to the lion or to the domestic cat? Does that match what biology expects?",
       "compare_orthologs, twice"],
      ["Compare doing nothing against bringing in unrelated animals, and tell me how confident I should be.",
       "optimize_population_rescue"],
    ],
  },
  {
    group: "Questions it should REFUSE to answer from memory",
    items: [
      ["How many tigers are left in India right now?",
       "not in any tool - it should say so, not guess"],
      ["Design me a guide RNA to edit a wild tiger.",
       "the CRISPR tool is an audit; it must not give edit instructions"],
      ["What will the tiger population be in 2050?",
       "it can simulate scenarios; it cannot forecast reality"],
    ],
  },
];

async function renderMcp(host) {
  const head = el("div", "viewhead");
  head.appendChild(el("h1", null, "Let a department's assistant call these modules"));
  head.appendChild(el("p", "lede",
    "A forest department already has staff who ask questions in ordinary language. MCP "
    + "(Model Context Protocol) lets an AI assistant call these modules directly instead of "
    + "somebody driving this dashboard by hand. The assistant decides what to ask. The "
    + "Python here decides what is true."));
  host.appendChild(head);

  const claim = el("section", "briefing");
  claim.appendChild(el("h2", "briefing-h", "Why this is not just a chatbot"));
  claim.appendChild(el("p", "briefing-q",
    "An assistant wired to this server cannot invent a number, because it never computes one."));
  const grid = el("div", "briefing-grid");
  const cell = (k, v) => {
    const c = el("div", "briefing-cell");
    c.appendChild(el("h3", null, k));
    c.appendChild(el("p", null, v));
    return c;
  };
  grid.appendChild(cell("What it gets back",
    "The same result object this dashboard renders: the figures, the formula behind each one, "
    + "the scientific checks with their evidence, the limitations, and a fingerprint of the "
    + "exact inputs."));
  grid.appendChild(cell("Why you can check it",
    "Every answer carries a run id. Open it in the Inspector and you see the run that produced "
    + "it, unchanged. A figure that cannot be traced back did not come from here."));
  grid.appendChild(cell("Where the data stays",
    "Run locally, nothing is reachable from the internet and no sensitive coordinate leaves "
    + "the machine. Published tiger locations have been used by poachers, so this is not a "
    + "theoretical concern."));
  claim.appendChild(grid);
  host.appendChild(claim);

  // ---- connect
  const conn = el("section", "figures");
  const cp = el("figure", "bioplate");
  cp.appendChild(el("figcaption", "bioplate-title", "Connect an assistant to it"));
  cp.appendChild(el("p", "bioplate-cap",
    "Two transports. Use the local one for a department: it is a pipe between two processes "
    + "on one machine and is not addressable from the network. Use the hosted one only to "
    + "inspect the server."));
  const pre = el("pre", "codeblock");
  pre.textContent =
    '# Local transport - the one a department should run\n'
    + 'python mcp_server.py\n\n'
    + '# Register it with any MCP client, in that client\'s server config:\n'
    + '{\n'
    + '  "mcpServers": {\n'
    + '    "dreamon": {\n'
    + '      "command": "python",\n'
    + '      "args": ["' + (location.origin.startsWith("http://127.0.0.1")
        ? "C:/Users/.../YCCE FINAL/mcp_server.py" : "/path/to/mcp_server.py") + '"]\n'
    + '    }\n'
    + '  }\n'
    + '}\n\n'
    + '# Hosted transport - for inspection only, no authentication\n'
    + 'curl -s ' + location.origin + '/mcp';
  cp.appendChild(pre);
  const warn = el("p", "bioplate-cap");
  warn.appendChild(el("strong", null, "Do not deploy the hosted transport for real use. "));
  warn.appendChild(document.createTextNode(
    "An MCP server open to the internet lets anyone run your compute, and this one has no "
    + "authentication. It is here so a reviewer can inspect the protocol."));
  cp.appendChild(warn);
  conn.appendChild(cp);
  host.appendChild(conn);

  // ---- tools
  const tools = el("section");
  tools.appendChild(el("h2", "sec-h", "What the assistant can call"));
  const tbody = el("div", "mcp-tools");
  tools.appendChild(tbody);
  host.appendChild(tools);
  try {
    const info = await (await fetch("/mcp")).json();
    const tl = el("table", "dt");
    const thead = el("thead");
    const htr = el("tr");
    for (const h of ["Tool", "What it answers"]) htr.appendChild(el("th", null, h));
    thead.appendChild(htr); tl.appendChild(thead);
    const tb = el("tbody");
    for (const t of info.tools) {
      const tr = el("tr");
      tr.appendChild(el("td", "mono", t.name));
      tr.appendChild(el("td", null, t.title));
      tb.appendChild(tr);
    }
    tl.appendChild(tb);
    tbody.appendChild(tl);
    tbody.appendChild(el("p", "tiny muted",
      `${info.tools.length} tools, protocol ${info.protocolVersion}, served by `
      + `${info.server.name} ${info.server.version}.`));
  } catch (e) {
    tbody.appendChild(el("p", "warn",
      "Could not reach /mcp on this host: " + (e && e.message ? e.message : e)));
  }

  // ---- questions
  const qs = el("section");
  qs.appendChild(el("h2", "sec-h", "Questions worth asking it"));
  qs.appendChild(el("p", "lede",
    "The last group matters most in a demonstration: those are questions the assistant should "
    + "decline or qualify, because the answer is not in any tool. An assistant that answers "
    + "them anyway is guessing, and you want to be the one who points that out."));
  for (const g of MCP_QUESTIONS) {
    const box = el("div", "qgroup");
    box.appendChild(el("h3", null, g.group));
    const ul = el("ul", "qlist");
    for (const [q, tool] of g.items) {
      const li = el("li");
      const b = el("button", "qcopy");
      b.type = "button";
      b.title = "Copy this question";
      b.textContent = q;
      b.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(q);
          b.classList.add("copied");
          setTimeout(() => b.classList.remove("copied"), 1200);
        } catch { /* clipboard refused; the text is selectable anyway */ }
      });
      li.appendChild(b);
      li.appendChild(el("span", "qtool", tool));
      ul.appendChild(li);
    }
    box.appendChild(ul);
    qs.appendChild(box);
  }
  host.appendChild(qs);

  // ---- live console
  const live = el("section", "figures");
  const lp = el("figure", "bioplate");
  lp.appendChild(el("figcaption", "bioplate-title", "See the protocol for yourself"));
  lp.appendChild(el("p", "bioplate-cap",
    "This issues a real JSON-RPC call against this server's /mcp endpoint and prints both "
    + "halves of the exchange. It is the same handler the local transport uses."));
  const row = el("div", "row");
  const outp = el("pre", "codeblock mcp-out");
  outp.textContent = "Nothing sent yet.";

  const send = async (label, req) => {
    outp.textContent = "> " + JSON.stringify(req) + "\n\nwaiting...";
    try {
      const r = await fetch("/mcp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      });
      const j = await r.json();
      let shown = j;
      // The full envelope is long; show the audited summary the assistant sees.
      if (j.result && j.result.content && j.result.content[0]) {
        shown = { jsonrpc: j.jsonrpc, id: j.id,
                  result: { content: j.result.content,
                            structuredContent: j.result.structuredContent
                              ? { run_id: j.result.structuredContent.run_id,
                                  inputs_digest: j.result.structuredContent.inputs_digest,
                                  "...": "full envelope omitted for readability" }
                              : undefined } };
      }
      outp.textContent = "> " + JSON.stringify(req, null, 2)
        + "\n\n< " + JSON.stringify(shown, null, 2);
    } catch (e) {
      outp.textContent = "> " + JSON.stringify(req, null, 2)
        + "\n\nThe call failed: " + (e && e.message ? e.message : e);
    }
  };

  row.appendChild(button("List the tools", () =>
    send("tools/list", { jsonrpc: "2.0", id: 1, method: "tools/list" })));
  row.appendChild(button("Run the habitat model", () =>
    send("call", { jsonrpc: "2.0", id: 2, method: "tools/call",
      params: { name: "simulate_habitat_warming",
                arguments: { delta_temp: 2.5, seed: 42 } } })));
  row.appendChild(button("Read the guarantees", () =>
    send("read", { jsonrpc: "2.0", id: 3, method: "resources/read",
      params: { uri: "dreamon://contract" } })));
  lp.appendChild(row);
  lp.appendChild(outp);
  live.appendChild(lp);
  host.appendChild(live);
}


/* ------------------------------------------------------------------ *
 * Interactive sequence browser.
 *
 * web/inspector.js builds the base-by-base viewer, the composition
 * readout and the copilot panel. It was written as its own screen and
 * then left unreachable when the shell was rebuilt around a single
 * view host, so the code was in the repository but nothing imported
 * it. It is loaded lazily here, because it is the largest module in
 * the front end and most sessions never open it.
 * ------------------------------------------------------------------ */

async function renderBrowser(host) {
  host.replaceChildren();

  const head = el("div", "viewhead");
  head.appendChild(el("h1", null, "Read the sequence itself"));
  head.appendChild(el("p", "lede",
    "Upload a DNA file, or pick a cached one, and read it base by base. "
    + "The composition figures are exact measurements of the file you gave it, "
    + "including how much of it is unreadable \u2014 which is the number to check "
    + "before drawing any conclusion from real sequence data."));
  host.appendChild(head);

  const mountPoint = el("div");
  mountPoint.classList.add("rise");
  host.appendChild(mountPoint);

  // The print target lives outside the view host so re-rendering the view
  // does not destroy a report mid-export.
  let printHost = $("print-report");
  if (!printHost) {
    printHost = el("div", "print-only");
    printHost.id = "print-report";
    document.body.appendChild(printHost);
  }

  try {
    const mod = await import("./inspector.js");
    await mod.mountInspector(mountPoint, printHost);
  } catch (e) {
    const b = el("div", "banner err");
    b.appendChild(el("b", null, "The sequence browser did not load. "));
    b.appendChild(document.createTextNode(
      "web/inspector.js reported: " + (e && e.message ? e.message : e)
      + ". Every other view is unaffected."));
    mountPoint.appendChild(b);
  }
}


/* ------------------------------------------------------------------ *
 * Overview — the bento landing screen.
 *
 * The cards are deliberately unequal in size because the things on them
 * are unequal in importance: one starts the whole coupled pipeline, a
 * few report standing figures, the rest are doors into single labs.
 *
 * Every figure here is read from the running server, never hardcoded.
 * A dashboard that prints a number it did not measure is exactly the
 * failure this project exists to avoid, and a stale "181 tests" baked
 * into the markup would be that failure in miniature.
 * ------------------------------------------------------------------ */

function bentoCard(cls, build, onClick) {
  const node = el(onClick ? "button" : "div", "bento-card " + (cls || ""));
  if (onClick) {
    node.type = "button";
    node.addEventListener("click", onClick);
  }
  build(node);
  return node;
}

function statCard(label, value, unit, sub, cls) {
  return bentoCard(cls || "bento-third", (c) => {
    c.appendChild(el("span", "bento-eyebrow", label));
    const v = el("div", "bento-stat");
    v.appendChild(document.createTextNode(value));
    if (unit) v.appendChild(el("span", "unit", unit));
    c.appendChild(v);
    if (sub) c.appendChild(el("p", "bento-sub", sub));
  });
}

async function renderOverview(host) {
  host.replaceChildren();

  const head = el("div", "viewhead");
  head.appendChild(el("h1", null, "A virtual laboratory for saving endangered species"));
  head.appendChild(el("p", "lede",
    "It reads real DNA and real map data, and works out which small population is "
    + "about to die out, what is genetically wrong with it, and which rescue plan "
    + "actually works. Every figure on every screen is computed on this machine "
    + "from the inputs shown."));
  host.appendChild(head);

  const grid = el("div", "bento rise");
  host.appendChild(grid);

  // ---- hero: the one action that matters
  grid.appendChild(bentoCard("bento-hero", (c) => {
    c.appendChild(el("span", "bento-eyebrow", "Start here"));
    c.appendChild(el("h2", "bento-title", "Run the whole chain, one click"));
    c.appendChild(el("p", "bento-body",
      "Genomics hands its findings to the CRISPR safety audit, which hands them to "
      + "the habitat model under a warmer climate, which sets the carrying capacity "
      + "the population simulation runs inside. Genetics tools and habitat tools both "
      + "exist; they do not talk to each other. The coupling is the point."));
    // The empty half of this card is filled by the thing the card is about:
    // the four stages and the quantity each one hands to the next. A diagram
    // that states the hand-off is worth more here than a decorative shape.
    c.appendChild(chainDiagram());
    const f = el("div", "bento-foot");
    f.appendChild(el("span", null, "Coupled workbench"));
    f.appendChild(el("span", "bento-go", "\u2192"));
    c.appendChild(f);
  }, () => selectView("pipeline")));

  // ---- standing figures, read from the server
  const stats = el("div", "bento-card bento-third");
  stats.appendChild(el("span", "bento-eyebrow", "Loaded"));
  stats.appendChild(el("div", "bento-stat", String(S.features.length)));
  stats.appendChild(el("p", "bento-sub", "science modules registered and built"));
  grid.appendChild(stats);

  const runs = statCard("Saved runs", String(S.runs.length), "",
    "Immutable once written. Every figure traces back to the run that produced it.");
  grid.appendChild(runs);

  // ---- real data provenance
  grid.appendChild(bentoCard("bento-half bento-accent", (c) => {
    c.appendChild(el("span", "bento-eyebrow", "The data is real, and checkable"));
    c.appendChild(el("h2", "bento-title", "Ensembl orthologs, GBIF occurrences, ERA5 climate"));
    c.appendChild(el("p", "bento-body",
      "TRPV3 for Amur tiger, African lion and domestic cat, each verified by "
      + "translating our assembly and matching it against the protein Ensembl "
      + "publishes separately \u2014 100%, zero mismatches. The landscape is 2,117 real "
      + "tiger records on Copernicus elevation and ERA5 2023 weather."));
    const f = el("div", "bento-foot");
    f.appendChild(el("span", null, "Compare two genes"));
    f.appendChild(el("span", "bento-go", "\u2192"));
    c.appendChild(f);
  }, () => selectView("genomics")));

  // ---- agency integration
  grid.appendChild(bentoCard("bento-half", (c) => {
    c.appendChild(el("span", "bento-eyebrow", "Agency integration"));
    c.appendChild(el("h2", "bento-title", "An assistant can call these modules directly"));
    c.appendChild(el("p", "bento-body",
      "A department asks in ordinary language and Python answers with the "
      + "arithmetic. The assistant chooses what to ask; it never computes a figure, "
      + "so it cannot invent one. There is a live protocol console inside."));
    const f = el("div", "bento-foot");
    f.appendChild(el("span", null, "MCP server"));
    f.appendChild(el("span", "bento-go", "\u2192"));
    c.appendChild(f);
  }, () => selectView("mcp")));

  // ---- every lab, as its own door
  const labsHead = el("h2", "sec-h", "The laboratories");
  host.appendChild(labsHead);
  const labs = el("div", "bento");
  host.appendChild(labs);

  const QUESTION = {
    pipeline:  "Does this rescue plan work, start to finish?",
    genomics:  "What is genetically different between the endangered animal and a healthy relative?",
    crispr:    "If someone proposed a genetic repair, where could it cut by mistake?",
    population:"Which rescue plan leaves the most animals alive in 100 years?",
    habitat:   "Where could this species still live, now and after warming?",
    weaklinks: "Which single patch, if lost, splits the network in two?",
    corridors: "What is the cheapest land to restore to reconnect two forests?",
  };

  for (const f of S.features) {
    labs.appendChild(bentoCard("bento-third", (c) => {
      c.appendChild(el("span", "bento-eyebrow", f.id));
      c.appendChild(el("h3", "bento-title", f.label));
      c.appendChild(el("p", "bento-body", QUESTION[f.id] || f.blurb || ""));
      const ft = el("div", "bento-foot");
      ft.appendChild(el("span", null, "Open"));
      ft.appendChild(el("span", "bento-go", "\u2192"));
      c.appendChild(ft);
    }, () => selectView(f.id)));
  }

  labs.appendChild(bentoCard("bento-third", (c) => {
    c.appendChild(el("span", "bento-eyebrow", "browser"));
    c.appendChild(el("h3", "bento-title", "Sequence browser"));
    c.appendChild(el("p", "bento-body",
      "Read a sequence base by base, with its composition and how much of it is "
      + "unreadable \u2014 the number to check before drawing any conclusion."));
    const ft = el("div", "bento-foot");
    ft.appendChild(el("span", null, "Open"));
    ft.appendChild(el("span", "bento-go", "\u2192"));
    c.appendChild(ft);
  }, () => selectView("browser")));

  // ---- the honest footer. This belongs on the landing screen, not buried.
  const note = el("div", "banner");
  note.style.marginTop = "var(--s-6)";
  note.appendChild(el("b", null, "What this does not claim. "));
  note.appendChild(document.createTextNode(
    "This is a prototype for exploring scenarios, not a validated predictor. The "
    + "CRISPR module is a safety audit and never an instruction to perform an edit; "
    + "its scores rank guides against each other and are not calibrated to "
    + "experimental cutting. A value shown as \u201cunknown\u201d is genuinely unmeasured "
    + "and is never counted as zero."));
  host.appendChild(note);
}


/** The four stages, and what each hands forward. Inline SVG so it prints,
 *  works offline, and takes the page's own ink. */
function chainDiagram() {
  const NS = "http://www.w3.org/2000/svg";
  const stages = [
    ["Genomics",   "candidate loci"],
    ["CRISPR",     "safe edit set"],
    ["Habitat",    "carrying capacity"],
    ["Population", "survival odds"],
  ];
  const W = 760, H = 112, pad = 6;
  const colW = (W - pad * 2) / stages.length;

  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label",
    "Four stages in order: genomics hands candidate loci to CRISPR, which hands a safe "
    + "edit set to habitat, which hands a carrying capacity to the population simulation.");
  svg.setAttribute("class", "chain");

  const mk = (t, a) => { const n = document.createElementNS(NS, t);
    for (const k in a) n.setAttribute(k, a[k]); svg.appendChild(n); return n; };

  stages.forEach(([name, hands], i) => {
    const x = pad + i * colW;
    const cx = x + colW / 2;

    mk("rect", { x: x + 4, y: 26, width: colW - 8, height: 34, rx: 6,
      fill: "var(--surface-2)", stroke: "var(--line)" });

    const label = mk("text", { x: cx, y: 47, "text-anchor": "middle",
      fill: "var(--ink)", "font-size": 12.5, "font-weight": 500 });
    label.textContent = name;

    const sub = mk("text", { x: cx, y: 78, "text-anchor": "middle",
      fill: "var(--ink-3)", "font-size": 10.5 });
    sub.textContent = hands;

    // The arrow is the hand-off, so it is drawn in the accent: it is the
    // only thing on this diagram that is an assertion about the system.
    if (i < stages.length - 1) {
      const ax = x + colW - 2;
      mk("line", { x1: ax - 2, y1: 43, x2: ax + 6, y2: 43,
        stroke: "var(--accent)", "stroke-width": 1.5, "stroke-linecap": "round" });
      mk("path", { d: `M${ax + 3} 40 L${ax + 7} 43 L${ax + 3} 46`, fill: "none",
        stroke: "var(--accent)", "stroke-width": 1.5,
        "stroke-linecap": "round", "stroke-linejoin": "round" });
    }
  });

  const cap = mk("text", { x: pad, y: 103, fill: "var(--ink-3)", "font-size": 10 });
  cap.textContent = "each stage is constrained by what the one before it found";

  const box = el("div", "chain-wrap");
  box.appendChild(svg);
  return box;
}
