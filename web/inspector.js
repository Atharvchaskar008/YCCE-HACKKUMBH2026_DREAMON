/**
 * DREAMON Responsive Two-Column Scientific Dashboard:
 * Left:  Species Context & DNA Upload, Real Dataset Analysis, Interactive DNA Sequence Viewer,
 *        Illustrative Before-and-After Simulation & Research Uncertainty.
 * Right: Scientific Copilot (Gemini / Deterministic Fallback), Suggested Questions,
 *        Europe PMC Scientific Evidence, Print-to-PDF Assessment Export.
 */
import { el, button } from "./shared/ui.js";
import { drawChart } from "./shared/charts.js";
import { dataTable } from "./shared/render.js";

const SUGGESTED = [
  "Explain this simulation.",
  "What are the documented concerns?",
  "What information is missing?",
  "How reliable is the available evidence?",
  "Summarise this assessment.",
];

const STATE = {
  catalogue: null,
  selectedSpecies: null,
  inspection: null,
  copilotReply: null,
  evidence: null,
  viewerOffset: 0,
  viewerWindow: 360,
  highlightAmbig: true,
  searchTerm: "",
};

async function apiJson(url, opts) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({ message: `HTTP ${res.status}` }));
  if (!res.ok) {
    throw new Error(data.message || `Request failed (${res.status})`);
  }
  return data;
}

function pill(text, cls = "neutral") {
  const s = el("span", `badge ${cls}`, text);
  return s;
}

function makeStatCard(label, value, unit = "", sub = "", badgeText = "", badgeCls = "real") {
  const c = el("div", "metric");
  const top = el("div", "row");
  top.style.justifyContent = "space-between";
  top.appendChild(el("div", "lab", label));
  if (badgeText) top.appendChild(pill(badgeText, badgeCls));
  c.appendChild(top);
  const v = el("div", "val");
  if (value === "unknown" || value === null || value === undefined) {
    v.className = "val unknown";
    v.textContent = "unknown";
  } else {
    v.textContent = String(value);
    if (unit) v.appendChild(el("span", "u", unit));
  }
  c.appendChild(v);
  if (sub) c.appendChild(el("div", "note", sub));
  return c;
}

export async function mountInspector(host, printHost) {
  host.replaceChildren();
  const shell = el("div", "inspector-shell");

  const headerBanner = el("div", "banner inspector-banner");
  headerBanner.innerHTML =
    "<b>DREAMON Genomic Inspector &amp; Scientific Copilot</b> — Real calculated sequence metrics are " +
    "strictly separated from clearly labelled illustrative synthetic simulations. Raw DNA sequences are " +
    "processed locally and <b>never transmitted</b> to external AI providers.";
  shell.appendChild(headerBanner);

  const twoCol = el("div", "inspector-grid");
  const leftCol = el("div", "inspector-col");
  const rightCol = el("div", "inspector-col");
  twoCol.appendChild(leftCol);
  twoCol.appendChild(rightCol);
  shell.appendChild(twoCol);
  host.appendChild(shell);

  // Containers in Left Column
  const uploadCard = el("div", "card");
  const analysisCard = el("div", "card");
  const viewerCard = el("div", "card");
  const simCard = el("div", "card");
  leftCol.append(uploadCard, analysisCard, viewerCard, simCard);

  // Containers in Right Column
  const copilotCard = el("div", "card");
  const evidenceCard = el("div", "card");
  const exportCard = el("div", "card");
  rightCol.append(copilotCard, evidenceCard, exportCard);

  // Load species catalogue
  try {
    STATE.catalogue = await apiJson("/api/species");
    STATE.selectedSpecies = STATE.catalogue.species[0] || null;
  } catch (err) {
    uploadCard.appendChild(el("div", "banner err", `Failed to load species catalogue: ${err.message}`));
    return;
  }

  // Render initial panels
  renderUploadPanel();
  renderEmptyPlaceholders();
  renderCopilotPanel();
  renderEvidencePanel();
  renderExportPanel();

  // Auto-run initial demo inspection & evidence lookup so dashboard is alive on load
  if (STATE.selectedSpecies) {
    await runInspection({ useDemo: true });
    await fetchEvidence(STATE.selectedSpecies.literature_query);
  }

  /* ------------------------------------------------ Left 1: Species & Upload */
  function renderUploadPanel() {
    uploadCard.replaceChildren();
    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "1. Species Context & DNA Upload"));
    headRow.appendChild(
      pill(
        STATE.catalogue.is_demonstration_data ? "Temporary Demo Adapter" : "Repository Catalogue",
        STATE.catalogue.is_demonstration_data ? "demo" : "real"
      )
    );
    uploadCard.appendChild(headRow);
    uploadCard.appendChild(el("p", "tiny muted", STATE.catalogue.notice));

    const formGrid = el("div", "grid2");
    formGrid.style.marginTop = "10px";

    // Species select
    const spLabel = el("label", "f");
    spLabel.innerHTML = "<span><b>Target species</b> - conservation context</span>";
    const spSelect = el("select");
    for (const sp of STATE.catalogue.species) {
      const opt = el("option", null, `${sp.common_name} (${sp.scientific_name})`);
      opt.value = sp.id;
      spLabel.appendChild(spSelect);
      spSelect.appendChild(opt);
    }
    if (STATE.selectedSpecies) spSelect.value = STATE.selectedSpecies.id;
    formGrid.appendChild(spLabel);

    // Scenario select
    const scLabel = el("label", "f");
    scLabel.innerHTML = "<span><b>Illustrative scenario</b> - synthetic visual</span>";
    const scSelect = el("select");
    scSelect.innerHTML = `
      <option value="bottleneck-recovery">Synthetic A: 12-Founder Bottleneck vs. Pairing</option>
      <option value="habitat-stress">Synthetic B: Genetic Retention Under +2.5 C</option>
    `;
    formGrid.appendChild(scLabel);
    scLabel.appendChild(scSelect);

    // Input mode
    const modeLabel = el("label", "f");
    modeLabel.innerHTML = "<span><b>Input mode</b> - FASTA or raw sequence</span>";
    const modeSelect = el("select");
    modeSelect.innerHTML = `
      <option value="fasta">FASTA format (&gt;header required)</option>
      <option value="manual">Manual sequence (header optional)</option>
    `;
    modeLabel.appendChild(modeSelect);
    formGrid.appendChild(modeLabel);

    // Seed input
    const seedLabel = el("label", "f");
    seedLabel.innerHTML = "<span><b>Seed</b> - reproducible illustrative run</span>";
    const seedInput = el("input");
    seedInput.type = "number";
    seedInput.value = "20260101";
    seedLabel.appendChild(seedInput);
    formGrid.appendChild(seedLabel);

    uploadCard.appendChild(formGrid);

    // Species info strip
    const spStrip = el("div", "species-strip");
    const updateSpStrip = () => {
      const sp = STATE.catalogue.species.find((s) => s.id === spSelect.value) || STATE.catalogue.species[0];
      STATE.selectedSpecies = sp;
      spStrip.innerHTML = `
        <div><b>Status:</b> ${sp.iucn_status} &middot; <b>Founders:</b> ${sp.surviving_founders} &middot;
        <b>Surrogate:</b> ${sp.closest_surrogate}</div>
        <div class="tiny muted"><b>Reference data:</b> ${sp.reference_data_availability.level} — ${sp.reference_data_availability.genome_assembly}</div>
      `;
    };
    updateSpStrip();
    uploadCard.appendChild(spStrip);

    // File upload + textarea
    const fileLabel = el("label", "f");
    fileLabel.style.marginTop = "10px";
    fileLabel.innerHTML = "<span><b>Upload FASTA file</b> - .fasta, .fa, .fna, .txt (max 4 MB)</span>";
    const fileInput = el("input");
    fileInput.type = "file";
    fileInput.accept = ".fasta,.fa,.fna,.txt";
    fileLabel.appendChild(fileInput);
    uploadCard.appendChild(fileLabel);

    const taLabel = el("label", "f");
    taLabel.style.marginTop = "8px";
    taLabel.innerHTML = "<span><b>DNA / FASTA Input</b> - paste sequence or upload above</span>";
    const ta = el("textarea");
    ta.rows = 4;
    ta.className = "mono";
    ta.placeholder = ">example_locus\nATGGCCATTGTAATGGGCCGCTGAAAGGGTGCCCGATAG...";
    taLabel.appendChild(ta);
    uploadCard.appendChild(taLabel);

    let uploadedName = "";
    fileInput.addEventListener("change", async () => {
      const f = fileInput.files && fileInput.files[0];
      if (!f) return;
      if (f.size > 4 * 1024 * 1024) {
        showErr(`${f.name} exceeds 4 MB safety limit.`);
        return;
      }
      uploadedName = f.name;
      ta.value = await f.text();
    });

    const errBox = el("div");
    function showErr(msg) {
      errBox.replaceChildren();
      if (msg) errBox.appendChild(el("div", "banner err", msg));
    }

    const btnRow = el("div", "row");
    btnRow.style.marginTop = "10px";
    const runBtn = button("Inspect & Simulate", async () => {
      showErr("");
      runBtn.disabled = true;
      runBtn.textContent = "Analyzing...";
      try {
        await runInspection({
          species_id: spSelect.value,
          scenario_id: scSelect.value,
          input_mode: modeSelect.value,
          seed: Number(seedInput.value) || 20260101,
          fasta_text: ta.value,
          source_name: uploadedName || "manual_input",
          use_demo: !ta.value.trim(),
        });
      } catch (e) {
        showErr(e.message);
      } finally {
        runBtn.disabled = false;
        runBtn.textContent = "Inspect & Simulate";
      }
    }, true);

    const demoBtn = button("Load Demo Sample", async () => {
      showErr("");
      uploadedName = "";
      ta.value = "";
      await runInspection({
        species_id: spSelect.value,
        scenario_id: scSelect.value,
        input_mode: "fasta",
        seed: Number(seedInput.value) || 20260101,
        use_demo: true,
      });
    });

    const clearBtn = button("Clear", () => {
      ta.value = "";
      fileInput.value = "";
      uploadedName = "";
      showErr("");
    });

    btnRow.append(runBtn, demoBtn, clearBtn);
    uploadCard.appendChild(btnRow);
    uploadCard.appendChild(errBox);

    spSelect.addEventListener("change", () => {
      updateSpStrip();
      if (STATE.selectedSpecies) {
        fetchEvidence(STATE.selectedSpecies.literature_query);
      }
    });

    // Save references for runInspection
    uploadCard._controls = { spSelect, scSelect, modeSelect, seedInput, ta, showErr };
  }

  function renderEmptyPlaceholders() {
    analysisCard.innerHTML = "<h2>2. Dataset Analysis</h2><p class='tiny muted'>Upload or load a DNA sequence to compute real nucleotide statistics.</p>";
    viewerCard.innerHTML = "<h2>3. Interactive DNA Sequence Viewer</h2><p class='tiny muted'>Sequence viewer will populate after inspection.</p>";
    simCard.innerHTML = "<h2>4. Illustrative Simulation &amp; Uncertainty</h2><p class='tiny muted'>Illustrative synthetic scenarios will appear after inspection.</p>";
  }

  async function runInspection(overrides = {}) {
    const ctrls = uploadCard._controls || {};
    const payload = {
      species_id: overrides.species_id || (ctrls.spSelect ? ctrls.spSelect.value : STATE.selectedSpecies?.id),
      scenario_id: overrides.scenario_id || (ctrls.scSelect ? ctrls.scSelect.value : "bottleneck-recovery"),
      input_mode: overrides.input_mode || (ctrls.modeSelect ? ctrls.modeSelect.value : "fasta"),
      seed: overrides.seed || (ctrls.seedInput ? Number(ctrls.seedInput.value) : 20260101),
      fasta_text: overrides.fasta_text !== undefined ? overrides.fasta_text : (ctrls.ta ? ctrls.ta.value : ""),
      source_name: overrides.source_name || "",
      use_demo: Boolean(overrides.use_demo),
    };
    const res = await apiJson("/api/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    STATE.inspection = res;
    STATE.viewerOffset = 0;
    STATE.copilotReply = null;
    renderAnalysisPanel();
    renderViewerPanel();
    renderSimulationPanel();
    renderCopilotPanel();
    renderExportPanel();
    updatePrintReport();
  }

  /* ------------------------------------------------ Left 2: Dataset Analysis */
  function renderAnalysisPanel() {
    analysisCard.replaceChildren();
    const st = STATE.inspection.real_statistics;
    const val = STATE.inspection.assessment_context.validation_results;

    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "2. Dataset Analysis"));
    headRow.appendChild(pill("REAL CALCULATED DATA", "real"));
    analysisCard.appendChild(headRow);
    analysisCard.appendChild(
      el("p", "tiny muted", `Source: ${STATE.inspection.source_name} · Digest: ${st.sequence_sha256} · Format: ${val.format}`)
    );

    const grid = el("div", "metrics");
    grid.style.marginTop = "10px";
    grid.appendChild(makeStatCard("Sequence length", st.sequence_length, "nt", `${st.record_count} FASTA record(s)`, "Real", "real"));
    grid.appendChild(makeStatCard("GC content", st.gc_content_pct, "%", `AT content: ${st.at_content_pct}%`, "Real", "real"));
    grid.appendChild(makeStatCard("Ambiguous bases", st.counts.ambiguous_total, "nt", `${st.percentages.ambiguous}% (N + IUPAC codes)`, "Real", "real"));
    grid.appendChild(makeStatCard("Dataset quality", st.quality_tier, "", `${st.counts.canonical_atgc} canonical A/T/G/C bases`, "Validated", "real"));
    analysisCard.appendChild(grid);

    if (st.warnings.length) {
      const warnBox = el("div", "banner");
      warnBox.style.marginTop = "12px";
      warnBox.innerHTML = "<b>Validation &amp; Quality Notices:</b>";
      const ul = el("ul", "ul-tight");
      for (const w of st.warnings) ul.appendChild(el("li", "tiny", w));
      warnBox.appendChild(ul);
      analysisCard.appendChild(warnBox);
    }

    const chartDiv = el("div");
    chartDiv.style.marginTop = "12px";
    drawChart(chartDiv, {
      id: "inspector-nuc-bar",
      kind: "bar",
      label: "Nucleotide distribution (real calculated base counts)",
      series: [{
        name: "Count (nt)",
        points: [
          ["A", st.counts.A],
          ["T / U", st.counts.T],
          ["G", st.counts.G],
          ["C", st.counts.C],
          ["Ambiguous", st.counts.ambiguous_total],
        ],
      }],
    });
    analysisCard.appendChild(chartDiv);

    const tblDiv = el("div");
    tblDiv.style.marginTop = "12px";
    dataTable(tblDiv, {
      label: "Extracted FASTA record metadata",
      columns: ["Primary ID", "Accession", "Length (nt)", "GC %", "Ambiguous", "Gaps Removed"],
      rows: st.records.map((r) => [
        r.primary_id, r.accession_token, r.length, r.gc_pct, r.ambiguous_count, r.gaps_removed,
      ]),
    });
    analysisCard.appendChild(tblDiv);
  }

  /* -------------------------------------------- Left 3: Interactive DNA Viewer */
  function renderViewerPanel() {
    viewerCard.replaceChildren();
    const st = STATE.inspection.real_statistics;
    const seq = st.viewer_sequence || "";

    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "3. Interactive DNA Sequence Viewer"));
    headRow.appendChild(pill(`${seq.length} nt preview`, "real"));
    viewerCard.appendChild(headRow);

    if (st.viewer_truncated) {
      viewerCard.appendChild(el("p", "tiny muted", `Displaying first ${seq.length} nt of ${st.sequence_length} nt total.`));
    }

    const controls = el("div", "row");
    controls.style.margin = "8px 0";

    const jumpInput = el("input");
    jumpInput.type = "number";
    jumpInput.min = "1";
    jumpInput.max = String(Math.max(1, seq.length));
    jumpInput.placeholder = "Jump to pos (1-based)";
    jumpInput.style.width = "140px";

    const motifInput = el("input");
    motifInput.type = "text";
    motifInput.placeholder = "Find motif (e.g. ATGG)";
    motifInput.value = STATE.searchTerm;
    motifInput.style.width = "150px";

    const jumpBtn = button("Go", () => {
      const pos = Math.max(1, Number(jumpInput.value) || 1) - 1;
      STATE.viewerOffset = Math.min(Math.max(0, seq.length - STATE.viewerWindow), Math.floor(pos / 60) * 60);
      drawSeqWindow();
    });

    const prevBtn = button("Prev", () => {
      STATE.viewerOffset = Math.max(0, STATE.viewerOffset - STATE.viewerWindow);
      drawSeqWindow();
    });
    const nextBtn = button("Next", () => {
      if (STATE.viewerOffset + STATE.viewerWindow < seq.length) {
        STATE.viewerOffset += STATE.viewerWindow;
        drawSeqWindow();
      }
    });

    const ambigToggle = el("label", "tiny row");
    const chk = el("input");
    chk.type = "checkbox";
    chk.checked = STATE.highlightAmbig;
    chk.addEventListener("change", () => {
      STATE.highlightAmbig = chk.checked;
      drawSeqWindow();
    });
    ambigToggle.append(chk, document.createTextNode("Highlight ambiguous"));

    controls.append(prevBtn, nextBtn, jumpInput, jumpBtn, motifInput, ambigToggle);
    viewerCard.appendChild(controls);

    const legend = el("div", "dna-legend tiny");
    legend.innerHTML =
      "<span class='base-chip b-A'>A</span> <span class='base-chip b-T'>T</span> " +
      "<span class='base-chip b-G'>G</span> <span class='base-chip b-C'>C</span> " +
      "<span class='base-chip b-AMB'>N / IUPAC Ambiguous</span>";
    viewerCard.appendChild(legend);

    const seqBox = el("div", "dna-viewer mono");
    viewerCard.appendChild(seqBox);

    const motifStatus = el("div", "tiny muted");
    motifStatus.style.marginTop = "4px";
    viewerCard.appendChild(motifStatus);

    function drawSeqWindow() {
      seqBox.replaceChildren();
      const start = STATE.viewerOffset;
      const end = Math.min(seq.length, start + STATE.viewerWindow);
      const slice = seq.slice(start, end);
      const q = (motifInput.value || "").trim().toUpperCase();
      STATE.searchTerm = q;

      const matchMask = new Set();
      let totalMatches = 0;
      if (q.length >= 2) {
        let idx = seq.indexOf(q);
        while (idx !== -1) {
          totalMatches++;
          if (idx >= start - q.length && idx < end) {
            for (let k = 0; k < q.length; k++) matchMask.add(idx + k);
          }
          idx = seq.indexOf(q, idx + 1);
        }
        motifStatus.textContent = totalMatches
          ? `Motif '${q}' found ${totalMatches} time(s) in inspected preview.`
          : `Motif '${q}' not found in inspected preview.`;
      } else {
        motifStatus.textContent = `Showing bases ${start + 1}..${end} of ${seq.length}.`;
      }

      for (let lineStart = 0; lineStart < slice.length; lineStart += 60) {
        const lineDiv = el("div", "dna-line");
        const coord = el("span", "dna-coord", String(start + lineStart + 1).padStart(5, " "));
        lineDiv.appendChild(coord);
        const lineStr = slice.slice(lineStart, lineStart + 60);
        for (let i = 0; i < lineStr.length; i++) {
          if (i > 0 && i % 10 === 0) lineDiv.appendChild(el("span", "dna-gap", " "));
          const ch = lineStr[i];
          const absIdx = start + lineStart + i;
          const isCanonical = ch === "A" || ch === "T" || ch === "G" || ch === "C";
          let cls = isCanonical ? `b-${ch}` : "b-AMB";
          if (!isCanonical && !STATE.highlightAmbig) cls = "b-PLAIN";
          if (matchMask.has(absIdx)) cls += " b-HIT";
          const b = el("span", `dna-b ${cls}`, ch);
          b.title = `Pos ${absIdx + 1}: ${ch}${isCanonical ? "" : " (Ambiguous IUPAC)"}`;
          lineDiv.appendChild(b);
        }
        seqBox.appendChild(lineDiv);
      }
    }

    motifInput.addEventListener("input", drawSeqWindow);
    drawSeqWindow();

    if (st.gc_windows && st.gc_windows.length > 1) {
      const gcDiv = el("div");
      gcDiv.style.marginTop = "12px";
      drawChart(gcDiv, {
        id: "inspector-gc-win",
        kind: "line",
        label: `Sliding-window GC% (${st.gc_window_size} nt window)`,
        x_label: "start position (nt)",
        y_label: "GC %",
        series: [{
          name: "GC %",
          points: st.gc_windows.filter((p) => typeof p[1] === "number"),
        }],
      });
      viewerCard.appendChild(gcDiv);
    }
  }

  /* --------------------------------------- Left 4: Illustrative Simulation */
  function renderSimulationPanel() {
    simCard.replaceChildren();
    const sim = STATE.inspection.illustrative_simulation;
    const sp = STATE.inspection.species;
    const unc = sim.research_uncertainty;

    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "4. Illustrative Before-and-After Simulation"));
    headRow.appendChild(pill("ILLUSTRATIVE SYNTHETIC", "demo"));
    simCard.appendChild(headRow);

    const warn = el("div", "banner");
    warn.style.marginTop = "8px";
    warn.innerHTML =
      `<b>${sim.banner}.</b> ${sim.description} Predefined synthetic curves are shown solely for ` +
      `conceptual comparison and do NOT represent experimentally validated genetic risk or editing protocols.`;
    simCard.appendChild(warn);

    const metrics = el("div", "metrics");
    metrics.appendChild(makeStatCard("Baseline Gen 50 He", sim.summary.before_he_gen50, "", `Inbreeding F: ${sim.summary.before_inbreeding_f_gen50}`, "Synthetic", "demo"));
    metrics.appendChild(makeStatCard("Illustrative Rescue Gen 50 He", sim.summary.after_he_gen50, "", `Inbreeding F: ${sim.summary.after_inbreeding_f_gen50}`, "Synthetic", "demo"));
    metrics.appendChild(makeStatCard("Illustrative Delta He", `+${sim.summary.illustrative_delta_he}`, "", `Seed ${sim.seed}`, "Synthetic", "demo"));
    metrics.appendChild(makeStatCard("Research Uncertainty", unc.overall_uncertainty, "", `Ref data: ${sp.reference_data_availability.level}`, "Audit", "warn"));
    simCard.appendChild(metrics);

    const chartDiv = el("div");
    chartDiv.style.marginTop = "12px";
    drawChart(chartDiv, {
      id: "inspector-sim-line",
      kind: "line",
      label: `${sim.scenario_label} (Predefined Synthetic Example)`,
      x_label: "generation",
      y_label: "Expected heterozygosity (He)",
      series: sim.series,
    });
    simCard.appendChild(chartDiv);

    const uncTitle = el("h3", null, "Reference Availability & Research Uncertainty");
    uncTitle.style.marginTop = "14px";
    simCard.appendChild(uncTitle);
    const ul = el("ul", "ul-tight");
    for (const f of unc.factors) ul.appendChild(el("li", "tiny", f));
    simCard.appendChild(ul);
  }

  /* ---------------------------------------------- Right 1: Scientific Copilot */
  function renderCopilotPanel() {
    copilotCard.replaceChildren();
    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "DREAMON Scientific Copilot"));
    headRow.appendChild(pill("Raw DNA Never Sent", "real"));
    copilotCard.appendChild(headRow);
    copilotCard.appendChild(
      el("p", "tiny muted", "Context-aware assistant grounded in species metadata, real calculated statistics, validation results, illustrative simulation outputs, and documented limitations.")
    );

    const chips = el("div", "copilot-chips");
    for (const qText of SUGGESTED) {
      const cBtn = el("button", "chip-btn", qText);
      cBtn.type = "button";
      cBtn.disabled = !STATE.inspection;
      cBtn.addEventListener("click", () => askCopilotQuestion(qText));
      chips.appendChild(cBtn);
    }
    copilotCard.appendChild(chips);

    const qForm = el("div", "row");
    qForm.style.marginTop = "10px";
    const qInput = el("input");
    qInput.type = "text";
    qInput.placeholder = "Ask about this assessment, concerns, evidence gaps...";
    qInput.style.flex = "1";
    const askBtn = button("Ask Copilot", () => askCopilotQuestion(qInput.value), true);
    askBtn.disabled = !STATE.inspection;
    qForm.append(qInput, askBtn);
    copilotCard.appendChild(qForm);

    qInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && STATE.inspection) askCopilotQuestion(qInput.value);
    });

    const respHost = el("div");
    respHost.style.marginTop = "12px";
    copilotCard.appendChild(respHost);

    async function askCopilotQuestion(questionText) {
      if (!STATE.inspection) return;
      respHost.innerHTML = "<p class='tiny muted'>Consulting Scientific Copilot...</p>";
      askBtn.disabled = true;
      try {
        const reply = await apiJson("/api/copilot", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            assessment_context: STATE.inspection.assessment_context,
            question: questionText || "Summarise this assessment.",
            evidence_articles: STATE.evidence?.articles || [],
          }),
        });
        STATE.copilotReply = { question: questionText || "Summarise this assessment.", ...reply };
        drawReply();
        updatePrintReport();
      } catch (err) {
        respHost.innerHTML = `<div class="banner err">Copilot error: ${err.message}</div>`;
      } finally {
        askBtn.disabled = false;
      }
    }

    function drawReply() {
      respHost.replaceChildren();
      const r = STATE.copilotReply;
      if (!r) {
        respHost.appendChild(el("p", "tiny muted", "Select a suggested question above or ask your own."));
        return;
      }
      const box = el("div", "copilot-reply");
      const modeRow = el("div", "row");
      modeRow.style.justifyContent = "space-between";
      modeRow.appendChild(pill(r.mode_label, r.mode === "gemini-api" ? "real" : "demo"));
      modeRow.appendChild(el("span", "tiny muted", `Q: ${r.question}`));
      box.appendChild(modeRow);

      if (r.fallback_reason) {
        box.appendChild(el("p", "tiny muted", r.fallback_reason));
      }

      const addSec = (title, content, isList = false) => {
        const sec = el("div", "copilot-sec");
        sec.appendChild(el("h4", null, title));
        if (isList) {
          if (!content || !content.length) {
            sec.appendChild(el("p", "tiny muted", "None reported in current context."));
          } else {
            const ul = el("ul", "ul-tight");
            for (const item of content) ul.appendChild(el("li", "tiny", item));
            sec.appendChild(ul);
          }
        } else {
          sec.appendChild(el("p", "tiny", content || "—"));
        }
        box.appendChild(sec);
      };

      addSec("Assessment Summary", r.assessment_summary, false);
      addSec("Documented Concerns", r.documented_concerns, true);
      addSec("Research Limitations", r.research_limitations, true);
      addSec("Evidence Gaps", r.evidence_gaps, true);

      const refSec = el("div", "copilot-sec");
      refSec.appendChild(el("h4", null, "Scientific References"));
      if (r.scientific_references && r.scientific_references.length) {
        const ul = el("ul", "ul-tight");
        for (const ref of r.scientific_references) {
          const li = el("li", "tiny");
          const a = el("a", null, `${ref.title} (${ref.year})`);
          a.href = ref.source_url;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          li.append(a, document.createTextNode(` — ${ref.authors}`));
          ul.appendChild(li);
        }
        refSec.appendChild(ul);
      } else {
        refSec.appendChild(el("p", "tiny muted", "No verified Europe PMC references currently attached (never fabricated)."));
      }
      box.appendChild(refSec);

      const disc = el("div", "banner");
      disc.style.marginTop = "8px";
      disc.style.marginBottom = "0";
      disc.textContent = r.scientific_disclaimer;
      box.appendChild(disc);

      respHost.appendChild(box);
    }

    drawReply();
  }

  /* --------------------------------------- Right 2: Europe PMC Evidence */
  function renderEvidencePanel() {
    evidenceCard.replaceChildren();
    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "Scientific Evidence (Europe PMC)"));
    headRow.appendChild(pill("Never Fabricated", "real"));
    evidenceCard.appendChild(headRow);

    const searchRow = el("div", "row");
    searchRow.style.marginTop = "8px";
    const qInput = el("input");
    qInput.type = "text";
    qInput.value = STATE.selectedSpecies?.literature_query || "conservation genetics";
    qInput.style.flex = "1";
    const searchBtn = button("Search", () => fetchEvidence(qInput.value));
    searchRow.append(qInput, searchBtn);
    evidenceCard.appendChild(searchRow);

    const listHost = el("div");
    listHost.style.marginTop = "10px";
    evidenceCard.appendChild(listHost);
    evidenceCard._controls = { qInput, listHost };
  }

  async function fetchEvidence(query) {
    const ctrls = evidenceCard._controls;
    if (!ctrls) return;
    ctrls.qInput.value = query;
    ctrls.listHost.innerHTML = "<p class='tiny muted'>Querying Europe PMC public API...</p>";
    try {
      const data = await apiJson(`/api/evidence?query=${encodeURIComponent(query)}&limit=5`);
      STATE.evidence = data;
      ctrls.listHost.replaceChildren();
      if (data.status !== "ok") {
        ctrls.listHost.appendChild(el("div", "banner", data.message));
      } else {
        ctrls.listHost.appendChild(el("p", "tiny muted", data.message));
      }
      for (const art of data.articles || []) {
        const item = el("div", "evidence-item");
        const a = el("a", "ev-title", art.title);
        a.href = art.source_url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        item.appendChild(a);
        item.appendChild(el("div", "tiny muted", `${art.authors} · ${art.journal} (${art.year})`));
        ctrls.listHost.appendChild(item);
      }
      updatePrintReport();
    } catch (err) {
      ctrls.listHost.innerHTML = `<div class="banner err">Evidence lookup failed: ${err.message}</div>`;
    }
  }

  /* -------------------------------------------- Right 3: Assessment Export */
  function renderExportPanel() {
    exportCard.replaceChildren();
    exportCard.appendChild(el("h2", null, "Assessment Export"));
    exportCard.appendChild(
      el("p", "tiny muted", "Generate a print-ready PDF report via your browser's print dialog or download the structured assessment JSON.")
    );

    const btnRow = el("div", "row");
    btnRow.style.marginTop = "10px";
    const printBtn = button("Export PDF Report (Print)", () => {
      updatePrintReport();
      window.print();
    }, true);
    printBtn.disabled = !STATE.inspection;

    const jsonBtn = button("Download Assessment JSON", () => {
      if (!STATE.inspection) return;
      const bundle = {
        assessment_context: STATE.inspection.assessment_context,
        copilot_response: STATE.copilotReply,
        europe_pmc_evidence: STATE.evidence,
        exported_utc: new Date().toISOString(),
      };
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `dreamon-assessment-${STATE.inspection.species.id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
    jsonBtn.disabled = !STATE.inspection;

    btnRow.append(printBtn, jsonBtn);
    exportCard.appendChild(btnRow);
  }

  function updatePrintReport() {
    if (!printHost || !STATE.inspection) return;
    const ctx = STATE.inspection.assessment_context;
    const sp = ctx.species;
    const ds = ctx.dataset_statistics;
    const sim = ctx.illustrative_simulation;
    const cop = STATE.copilotReply;
    const arts = STATE.evidence?.articles || [];

    printHost.innerHTML = `
      <h1>DREAMON Scientific Assessment Report</h1>
      <p class="tiny">Generated: ${new Date().toISOString()} &middot; Seed: ${ctx.seed} &middot; Source: ${ctx.source_name}</p>
      <h2>1. Species Information (${sp.is_demonstration_data ? "Demonstration Adapter" : "Repository Catalogue"})</h2>
      <p><b>${sp.common_name}</b> (<i>${sp.scientific_name}</i>) &mdash; Status: ${sp.iucn_status}; Surviving Founders: ${sp.surviving_founders}; Closest Surrogate: ${sp.closest_surrogate}.</p>
      <p><b>Reference Data Availability:</b> ${sp.reference_data_availability.level} (${sp.reference_data_availability.genome_assembly})</p>
      <h2>2. Real Calculated Sequence Statistics</h2>
      <ul>
        <li>Sequence Length: ${ds.sequence_length} nt (${ds.record_count} record(s), SHA-256: ${ds.sequence_sha256})</li>
        <li>Nucleotide Counts: A=${ds.counts.A}, T/U=${ds.counts.T}, G=${ds.counts.G}, C=${ds.counts.C}, Ambiguous=${ds.counts.ambiguous_total} (${ds.percentages.ambiguous}%)</li>
        <li>GC Content: ${ds.gc_content_pct}% &middot; AT Content: ${ds.at_content_pct}% &middot; Dataset Quality Tier: ${ds.quality_tier}</li>
      </ul>
      <h2>3. Illustrative Synthetic Simulation (${sim.banner})</h2>
      <p>Scenario: ${sim.scenario_label}. Baseline Gen 50 He: ${sim.summary.before_he_gen50} (F=${sim.summary.before_inbreeding_f_gen50}) vs. Illustrative Rescue Gen 50 He: ${sim.summary.after_he_gen50} (F=${sim.summary.after_inbreeding_f_gen50}), Delta He: +${sim.summary.illustrative_delta_he}. Overall Research Uncertainty: ${sim.research_uncertainty.overall_uncertainty}.</p>
      <h2>4. Scientific Copilot Explanation</h2>
      ${cop ? `<p><b>Mode:</b> ${cop.mode_label}</p><p>${cop.assessment_summary}</p>` : "<p>No Copilot query run before export.</p>"}
      <h2>5. Research Limitations &amp; Disclaimer</h2>
      <ul>${ctx.documented_limitations.map((l) => `<li>${l}</li>`).join("")}</ul>
      <h2>6. Scientific References (Europe PMC)</h2>
      ${arts.length ? `<ul>${arts.map((a) => `<li>${a.title} — ${a.authors} (${a.year}) [${a.source_url}]</li>`).join("")}</ul>` : "<p>No live Europe PMC references attached.</p>"}
    `;
  }
}
