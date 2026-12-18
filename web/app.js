/**
 * DREAMON shell: navigation, active run, saved immutable runs, one-click repeat,
 * export, evidence drawer, and a question box restricted to the selected run.
 * Lead-owned.
 */
import { el, button } from "./shared/ui.js";
import { metricRow, dataTable, bulletList, citeLink } from "./shared/render.js";
import { drawChart } from "./shared/charts.js";
import { mountInspector } from "./inspector.js";

const S = {
  view: "inspector",
  features: [], activeFeature: null, readInputs: null,
  runs: [], current: null, defaultSeed: 20260101, lastRequest: null,
};

const $ = (id) => document.getElementById(id);
const api = async (path, opts) => {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({ message: `HTTP ${r.status}` }));
  if (!r.ok) throw Object.assign(new Error(body.message || `HTTP ${r.status}`), { body });
  return body;
};

/* ------------------------------------------------------------------ boot */
function setView(mode) {
  S.view = mode;
  const isInsp = mode === "inspector";
  $("inspector-host").style.display = isInsp ? "block" : "none";
  $("workbench-wrap").style.display = isInsp ? "none" : "block";
  $("drawer-panel").style.display = isInsp ? "none" : "block";
  $("main-layout").classList.toggle("full-work", isInsp);
  $("nav-inspector").setAttribute("aria-current", String(isInsp));
  if (isInsp) {
    S.activeFeature = null;
    markNav();
  }
}

async function boot() {
  $("nav-inspector").addEventListener("click", () => setView("inspector"));
  const info = await api("/api/features");
  S.features = info.features;
  S.defaultSeed = info.default_seed;
  S.defaultFeature = info.default_feature || (info.features[0] || {}).id;
  renderFeatureNav();
  await refreshRuns();
  setView("inspector");
  await mountInspector($("inspector-host"), $("print-report"));
}

function renderFeatureNav() {
  const host = $("nav-features");
  host.replaceChildren();
  for (const f of S.features) {
    const b = el("button", "nav-item");
    b.type = "button";
    b.appendChild(document.createTextNode(f.label));
    b.appendChild(el("span", "sub", f.blurb));
    b.addEventListener("click", () => selectFeature(f.id));
    b.dataset.feature = f.id;
    host.appendChild(b);
  }
}

async function refreshRuns() {
  const { runs } = await api("/api/runs");
  S.runs = runs;
  const host = $("nav-runs");
  host.replaceChildren();
  if (!runs.length) {
    host.appendChild(el("p", "tiny muted", "No runs yet."));
    return;
  }
  for (const r of runs.slice(0, 24)) {
    const b = el("button", "nav-item");
    b.type = "button";
    b.appendChild(document.createTextNode(r.feature));
    b.appendChild(el("span", "sub", `${r.started_utc.slice(11, 19)} UTC - seed ${r.seed}`));
    b.dataset.runId = r.run_id;
    b.addEventListener("click", () => openRun(r.run_id));
    host.appendChild(b);
  }
  markNav();
}

function markNav() {
  for (const b of document.querySelectorAll("[data-feature]")) {
    b.setAttribute("aria-current", String(b.dataset.feature === S.activeFeature));
  }
  for (const b of document.querySelectorAll("[data-run-id]")) {
    b.setAttribute("aria-current", String(S.current && b.dataset.runId === S.current.run_id));
  }
}

/* -------------------------------------------------------------- the form */
async function selectFeature(fid) {
  setView("workbench");
  S.activeFeature = fid;
  markNav();
  const f = S.features.find((x) => x.id === fid);
  const host = $("panel-host");
  host.replaceChildren();

  const card = el("div", "card");
  card.appendChild(el("h2", null, f.label));
  card.appendChild(el("p", "tiny muted", f.blurb));
  const formHost = el("div");
  formHost.className = "grid2";
  formHost.style.margin = "12px 0";
  card.appendChild(formHost);

  const seedWrap = el("div", "row");
  seedWrap.style.marginTop = "4px";
  const seedLabel = el("label", "f");
  const sp = el("span");
  sp.appendChild(el("b", null, "Seed"));
  sp.appendChild(document.createTextNode(" - same seed reproduces the run exactly"));
  seedLabel.appendChild(sp);
  const seedInput = el("input");
  seedInput.type = "number";
  seedInput.value = S.defaultSeed;
  seedLabel.appendChild(seedInput);
  seedLabel.style.maxWidth = "220px";
  seedWrap.appendChild(seedLabel);
  card.appendChild(seedWrap);

  const actions = el("div", "row");
  actions.style.marginTop = "12px";
  const runBtn = button("Run", () => execute(fid, seedInput), true);
  actions.appendChild(runBtn);
  const repeat = button("Repeat last run", () => repeatLast());
  repeat.disabled = !S.lastRequest;
  actions.appendChild(repeat);
  card.appendChild(actions);

  const errHost = el("div");
  card.appendChild(errHost);
  host.appendChild(card);

  try {
    const mod = await import(`/features/${fid}/panel.js`);
    S.readInputs = mod.renderForm(formHost);
    S.renderResult = mod.renderResult || null;
  } catch (e) {
    S.readInputs = null;
    S.renderResult = null;
    const b = el("div", "banner err");
    b.innerHTML = `<b>Module not available.</b> <span class="mono">features/${fid}/panel.js</span> did not load: ${e.message}. The backend may still work.`;
    errHost.appendChild(b);
  }
}

async function execute(fid, seedInput) {
  const errHost = $("panel-host").querySelector(".card");
  const old = errHost.querySelector(".banner.err.runtime");
  if (old) old.remove();

  let payload = {};
  try {
    payload = S.readInputs ? await S.readInputs() : {};
  } catch (e) {
    return showRunError(e.message);
  }
  const req = {
    schema: "dreamon.request.v1", feature: fid,
    seed: Number(seedInput.value) || S.defaultSeed, payload,
  };
  S.lastRequest = req;

  const btns = document.querySelectorAll(".card .btn");
  btns.forEach((b) => (b.disabled = true));
  try {
    const result = await api("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    });
    await refreshRuns();
    showResult(result);
  } catch (e) {
    showRunError(e.body ? `${e.body.code}: ${e.body.message}` : e.message);
  } finally {
    btns.forEach((b) => (b.disabled = false));
  }
}

async function repeatLast() {
  if (!S.lastRequest) return;
  const result = await api("/api/run", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(S.lastRequest),
  });
  await refreshRuns();
  showResult(result);
}

function showRunError(msg) {
  const card = $("panel-host").querySelector(".card");
  const b = el("div", "banner err runtime");
  b.innerHTML = `<b>Run rejected.</b> ${msg}`;
  card.appendChild(b);
}

/* ------------------------------------------------------------- the result */
async function openRun(runId) {
  setView("workbench");
  showResult(await api(`/api/runs/${runId}`));
}

function showResult(run) {
  S.current = run;
  markNav();
  const host = $("result-host");
  host.replaceChildren();

  // header + provenance
  const head = el("div", "card");
  head.appendChild(el("h2", null, run.title));
  head.appendChild(el("p", "headline", run.headline));
  const prov = el("p", "tiny muted mono");
  prov.textContent = `${run.run_id} - seed ${run.seed} - ${run.started_utc} - ${run.duration_ms} ms - ${run.engine} - inputs ${run.inputs_digest}`;
  head.appendChild(prov);
  const row = el("div", "row");
  row.style.marginTop = "10px";
  row.appendChild(button("Repeat this run", async () => {
    const result = await api("/api/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        schema: "dreamon.request.v1", feature: run.feature,
        seed: run.seed, payload: reconstructPayload(run),
      }),
    });
    await refreshRuns();
    showResult(result);
    alert(result.inputs_digest === run.inputs_digest
      ? `Reproduced. Inputs digest matches:\n${result.inputs_digest}`
      : `Digest DIFFERS:\n${run.inputs_digest}\n${result.inputs_digest}`);
  }));
  const dl = el("a", "btn", "Export JSON");
  dl.href = `/api/export/${run.run_id}.json`;
  dl.style.textDecoration = "none";
  row.appendChild(dl);
  head.appendChild(row);
  host.appendChild(head);

  if (run.metrics.length) {
    const c = el("div", "card");
    c.appendChild(el("h3", null, "Measured results"));
    metricRow(c, run.metrics);
    host.appendChild(c);
  }

  // feature-specific view, then the generic safety net
  if (S.renderResult && S.activeFeature === run.feature) {
    const c = el("div", "card");
    try {
      S.renderResult(c, run);
      if (c.childNodes.length) host.appendChild(c);
    } catch (e) {
      c.appendChild(el("p", "empty", `panel renderResult failed: ${e.message}`));
      host.appendChild(c);
    }
  } else {
    for (const ch of run.charts) {
      const c = el("div", "card");
      drawChart(c, ch);
      host.appendChild(c);
    }
    for (const t of run.tables) {
      const c = el("div", "card");
      dataTable(c, t);
      host.appendChild(c);
    }
  }

  const meta = el("div", "card");
  bulletList(meta, "Assumptions", run.assumptions);
  bulletList(meta, "Limitations", run.limitations);
  if (run.gates.length) {
    meta.appendChild(el("h3", null, "Scientific gates"));
    for (const g of run.gates) {
      const d = el("div", "gate");
      d.appendChild(el("span", `pill ${g.state}`, g.state));
      const t = el("div");
      t.appendChild(el("div", null, g.id));
      t.appendChild(el("div", "tiny muted", g.reason));
      d.appendChild(t);
      meta.appendChild(d);
    }
  }
  host.appendChild(meta);

  renderQuestionBox(host, run);
  renderDrawer(run);
  $("work").scrollTop = 0;
}

function reconstructPayload(run) {
  // Repeat uses the live form so inputs stay visible and auditable.
  return S.lastRequest && S.lastRequest.feature === run.feature
    ? S.lastRequest.payload : {};
}

/* ------------------------------------------------------------ the drawer */
function renderDrawer(run) {
  const host = $("drawer-body");
  host.replaceChildren();
  const h = el("p", "tiny muted");
  h.textContent = `${run.citations.length} sources for ${run.run_id}`;
  host.appendChild(h);
  for (const c of run.citations) {
    const d = el("div", "src");
    d.id = `src-${c.id}`;
    d.appendChild(el("div", "sid", `${c.id} - ${c.kind}`));
    d.appendChild(el("div", "slab", c.label));
    d.appendChild(el("div", "sval", String(c.value)));
    if (c.detail) d.appendChild(el("div", "sdet", c.detail));
    host.appendChild(d);
  }
}

document.addEventListener("dreamon:cite", (e) => {
  const t = document.getElementById(`src-${e.detail.id}`);
  if (!t) return;
  t.scrollIntoView({ behavior: "smooth", block: "center" });
  t.classList.add("cite-target");
  setTimeout(() => t.classList.remove("cite-target"), 1600);
});

/* -------------------------------------------------------- the question box */
function renderQuestionBox(host, run) {
  const c = el("div", "card qa");
  c.appendChild(el("h3", null, "Ask this run"));
  c.appendChild(el("p", "tiny muted",
    "Answers come from deterministic local retrieval over this run's measured facts only. "
    + "No language model, no API key, no inference. A chatbot cannot supply scientific results."));
  const ta = el("textarea");
  ta.rows = 2;
  ta.placeholder = "e.g. what is the extinction risk, which sources, what is unknown, which gates are open";
  c.appendChild(ta);
  const out = el("div");
  const ask = async () => {
    out.replaceChildren();
    const res = await api("/api/ask", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run_id: run.run_id, question: ta.value }),
    });
    const a = el("div", "ans");
    a.appendChild(el("div", null, res.answer));
    for (const f of res.facts) {
      const d = el("div", "fact");
      d.appendChild(document.createTextNode(f.text + " "));
      d.appendChild(citeLink(f.id));
      for (const cid of f.cites) if (cid !== f.id) d.appendChild(citeLink(cid));
      a.appendChild(d);
    }
    if (res.notice) a.appendChild(el("p", "tiny muted", res.notice));
    out.appendChild(a);
  };
  const row = el("div", "row");
  row.style.marginTop = "8px";
  row.appendChild(button("Ask", ask, true));
  c.appendChild(row);
  c.appendChild(out);
  ta.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) ask();
  });
  host.appendChild(c);
}

/* ------------------------------------------------------------------ theme */
$("theme-toggle").addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme");
  const next = cur === "dark" ? "light" : cur === "light" ? "dark" : "dark";
  document.documentElement.setAttribute("data-theme", next);
});

boot().catch((e) => {
  document.getElementById("panel-host").innerHTML =
    `<div class="banner err"><b>Shell failed to start.</b> ${e.message}</div>`;
});
