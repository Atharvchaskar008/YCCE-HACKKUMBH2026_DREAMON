/** DNA file measurements. */
import { el, button } from "./shared/ui.js";
import { drawChart } from "./shared/charts.js";
import { dataTable } from "./shared/render.js";
import { readSequenceFile, sequenceTypes } from "./shared/sequence-file.js";

const STATE = {
  inspection: null,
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
  headerBanner.textContent = "We measure the supplied sequence. File checks cannot verify its origin.";
  STATE.inspection = null;
  printHost.replaceChildren();
  shell.appendChild(headerBanner);

  const uploadCard = el("div", "card");
  const analysisCard = el("div", "card");
  const viewerCard = el("div", "card");
  const column = el("div", "inspector-col");
  column.append(uploadCard, analysisCard, viewerCard);
  shell.appendChild(column);
  host.appendChild(shell);

  // Render initial panels
  renderUploadPanel();
  renderEmptyPlaceholders();

  function renderUploadPanel() {
    uploadCard.append(el("h2", "", "1. Add your DNA file"));
    const formGrid = el("div", "grid2");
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

    uploadCard.appendChild(formGrid);
    // File upload + textarea
    const fileLabel = el("label", "f");
    fileLabel.style.marginTop = "10px";
    fileLabel.innerHTML = "<span><b>Choose a DNA file</b> · FASTA, text or PDF up to 4 MB. PDFs must contain selectable FASTA text only.</span>";
    const fileInput = el("input");
    fileInput.type = "file";
    fileInput.accept = sequenceTypes;
    fileLabel.appendChild(fileInput);
    uploadCard.appendChild(fileLabel);

    const taLabel = el("label", "f");
    taLabel.style.marginTop = "8px";
    taLabel.innerHTML = "<span><b>DNA / FASTA Input</b> - paste sequence or upload above</span>";
    const ta = el("textarea");
    ta.rows = 4;
    ta.className = "mono";
    ta.placeholder = "FASTA needs a > header. For letters alone, choose Manual sequence.";
    taLabel.appendChild(ta);
    uploadCard.appendChild(taLabel);
    const errBox = el("div");
    errBox.setAttribute("role", "alert");
    let uploadedName = "";
    let revision = 0;
    function reset() {
      revision++;
      STATE.inspection = null;
      printHost.replaceChildren();
      renderEmptyPlaceholders();
      errBox.replaceChildren();
      runBtn.disabled = false;
      runBtn.textContent = "Inspect sequence";
    }
    function warn(message) {
      errBox.replaceChildren(el("div", "banner err", message));
    }
    fileInput.onchange = async () => {
      const file = fileInput.files[0];
      if (!file) return;
      reset();
      ta.value = uploadedName = "";
      const ticket = revision;
      runBtn.disabled = true;
      try {
        const text = await readSequenceFile(file);
        if (ticket !== revision) return;
        if (!text.trim()) return warn("Choose a file containing a sequence.");
        uploadedName = file.name;
        ta.value = text;
      } catch (error) {
        if (ticket === revision) warn(error.message);
      } finally {
        if (ticket === revision) runBtn.disabled = false;
      }
    };
    ta.oninput = () => { fileInput.value = uploadedName = ""; reset(); };
    modeSelect.onchange = reset;
    const runBtn = button("Inspect sequence", async () => {
      reset();
      const ticket = revision;
      if (!ta.value.trim()) return warn("Upload a FASTA file or paste a sequence first.");
      if (modeSelect.value === "fasta" && !ta.value.trimStart().startsWith(">"))
        return warn("FASTA needs a header starting with >. For letters alone, choose Manual sequence.");
      runBtn.disabled = true;
      runBtn.textContent = "Checking file...";
      try {
        const res = await apiJson("/api/inspect", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ measurements_only: true, input_mode: modeSelect.value,
            fasta_text: ta.value, source_name: uploadedName || "Pasted sequence" }),
        });
        if (revision !== ticket || !host.isConnected) return;
        if (!res.real_statistics?.sequence_length || !res.assessment_context?.measurements_only)
          return warn("No measurements returned. Check the server and try again.");
        STATE.inspection = res;
        STATE.viewerOffset = 0;
        renderAnalysisPanel();
        renderViewerPanel();
        updatePrintReport();
      } catch (e) {
        if (ticket === revision && host.isConnected) {
          reset();
          warn(e instanceof TypeError ? "Could not load the report. Check the connection and try again." : e.message);
        }
      } finally {
        if (ticket === revision) {
          runBtn.disabled = false;
          runBtn.textContent = "Inspect sequence";
        }
      }
    }, true);
    const row = el("div", "row");
    row.append(runBtn, button("Clear", () => {
      ta.value = fileInput.value = uploadedName = "";
      reset();
    }));
    uploadCard.append(row, errBox);
  }

  function renderEmptyPlaceholders() {
    analysisCard.replaceChildren(el("p", "", "Letter counts appear after the file passes validation."));
    viewerCard.replaceChildren();
  }

  function renderAnalysisPanel() {
    analysisCard.replaceChildren();
    const st = STATE.inspection.real_statistics;
    const val = STATE.inspection.assessment_context.validation_results;

    const headRow = el("div", "row");
    headRow.style.justifyContent = "space-between";
    headRow.appendChild(el("h2", null, "2. Dataset Analysis"));
    const testData = st.records.some(r => /^synth(?:etic)?[_ -]/i.test(r.primary_id));
    headRow.appendChild(pill(testData ? "Synthetic test file" : "From your file", testData ? "neutral" : "real"));
    analysisCard.appendChild(headRow);
    analysisCard.appendChild(el("p", "", sequenceSummary(st)));
    const source = el("details");
    source.append(el("summary", "", "File details"),
      el("p", "tiny muted", `${STATE.inspection.source_name} (${val.format}) · SHA-256 ${st.sequence_sha256}`));
    analysisCard.appendChild(source);

    const grid = el("div", "metrics");
    grid.style.marginTop = "10px";
    grid.appendChild(makeStatCard("Sequence length", st.sequence_length, "nt", `${st.record_count} FASTA record(s)`, "Measured", "real"));
    grid.appendChild(makeStatCard("GC content", st.gc_content_pct, "%",
      Number.isFinite(st.at_content_pct) ? `AT content: ${st.at_content_pct}%` : "No clear letters to measure", "Measured", "real"));
    grid.appendChild(makeStatCard("Ambiguous bases", st.counts.ambiguous_total, "nt", `${st.percentages.ambiguous}% (N + IUPAC codes)`, "Measured", "real"));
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
      label: "DNA letters in this file",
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

  function sequenceSummary(ds) {
    const unclear = ds.counts.ambiguous_total;
    return `The file contains ${ds.sequence_length.toLocaleString("en-US")} DNA letters. `
      + (unclear === 0 ? "All letters are clear." :
        `${unclear} ${unclear === 1 ? "letter is" : "letters are"} uncertain (${ds.percentages.ambiguous}%).`);
  }

  function updatePrintReport() {
    if (!printHost || !STATE.inspection) return;
    const ctx = STATE.inspection.assessment_context;
    const ds = ctx.dataset_statistics;
    printHost.replaceChildren(
      el("h1", "", "DREAMON DNA file report"),
      el("p", "tiny", `${ctx.source_name} | ${new Date().toISOString().slice(0, 10)} | Sequence ID ${ds.sequence_sha256.slice(-12)}`),
      el("h2", "", "What the file shows"),
      el("p", "", sequenceSummary(ds)),
      el("p", "", Number.isFinite(ds.gc_content_pct) ? `G and C make up ${ds.gc_content_pct}% of the identified letters.` :
        "No clear letters were found, so the G and C percentage is unknown."),
    );
    const plot = analysisCard.querySelector(".chart-wrap");
    if (plot) printHost.append(plot.cloneNode(true));
    printHost.append(el("h2", "", "Limits"),
      el("p", "", "A sequence alone cannot confirm a species or show that a rescue plan is safe."));
    for (const warning of ctx.validation_results.warnings || []) printHost.append(el("p", "", warning));
  }
}
