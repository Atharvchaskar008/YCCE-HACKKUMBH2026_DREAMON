/** Comparative genomics panel. */
import { numberField, selectField, note, el } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";
import { readSequenceFile, sequenceTypes } from "../../web/shared/sequence-file.js";

function fastaBox(host, name, label) {
  const wrap = el("div", "f dna-upload");
  const title = el("label", null, label);
  const file = el("input");
  file.id = title.htmlFor = name + "-file";
  file.type = "file";
  file.accept = sequenceTypes;
  const status = el("small");
  status.setAttribute("role", "status");
  const ta = el("textarea");
  ta.rows = 2;
  ta.placeholder = "Or paste FASTA starting with >";
  ta.setAttribute("aria-label", label + " FASTA text");
  ta.name = name;
  wrap.append(title, file, status, ta);
  host.appendChild(wrap);

  let version = 0;
  function message(text, error = false) {
    status.textContent = text;
    status.classList.toggle("invalid", error);
  }
  function reset() {
    version++;
    file.value = "";
    message(ta.value.trim() ? "Text entered" : "Drop one file here");
  }
  reset();
  ta.addEventListener("input", reset);
  ta.addEventListener("preset-loaded", () => {
    reset();
    message("Reference loaded");
  });
  async function load(files) {
    if (!files?.length) return;
    const request = ++version;
    ta.value = "";
    file.dispatchEvent(new Event("input", { bubbles: true }));
    message("Reading file...");
    try {
      if (files.length !== 1) throw new Error("Drop one file in each box.");
      const selected = files[0];
      const text = (await readSequenceFile(selected)).trim();
      if (request !== version) return;
      if (!text.startsWith(">")) throw new Error("Choose a FASTA record starting with >.");
      ta.value = text;
      message(selected.name + " loaded");
    } catch (error) {
      if (request !== version) return;
      file.value = "";
      message(error.message, true);
    }
  }
  file.addEventListener("change", () => load(file.files));
  wrap.addEventListener("dragover", event => {
    event.preventDefault();
    wrap.classList.add("dragging");
  });
  wrap.addEventListener("dragleave", () => wrap.classList.remove("dragging"));
  wrap.addEventListener("drop", event => {
    event.preventDefault();
    wrap.classList.remove("dragging");
    file.value = "";
    load(event.dataTransfer.files);
  });
  return ta;
}

export function renderForm(host) {
  const F = {};
  note(host, "Upload two files for the same gene. Use FASTA, TXT or a PDF with selectable FASTA text (4 MB each). Only the first record is compared.");
  const pair = el("div", "dna-pair");
  host.appendChild(pair);
  F.surrogate_fasta = fastaBox(pair, "surrogate_fasta", "1. First DNA file (surrogate)");
  F.target_fasta = fastaBox(pair, "target_fasta", "2. Second DNA file (target)");
  const settings = el("div", "grid2 dna-settings");
  host.appendChild(settings);
  F.kmer = numberField(settings, "kmer", "k-mer size", 12,
    { min: 6, max: 24, hint: "seed length for diagonal anchoring" });
  F.band = numberField(settings, "band", "Alignment band", 64,
    { min: 8, max: 4096, hint: "widened automatically if too narrow" });
  F.window = numberField(settings, "window", "Divergence window", 90,
    { min: 10, max: 2000, hint: "nt per sliding window" });
  F.cds_start = numberField(settings, "cds_start", "CDS start", -1,
    { min: -1, hint: "-1 = detect longest ORF across 6 frames" });
  F.align_mode = selectField(settings, "align_mode", "Alignment mode",
    [["banded", "banded (fast, k-mer anchored)"], ["naive", "naive full matrix (benchmark)"]],
    "banded", "naive is the O(n*m) reference path");

  return function readInputs() {
    const out = {
      surrogate_fasta: F.surrogate_fasta.value.trim(),
      target_fasta: F.target_fasta.value.trim(),
      align_mode: F.align_mode.value,
    };
    for (const k of ["kmer", "band", "window", "cds_start"]) {
      const v = Number(F[k].value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    const a = out.surrogate_fasta, b = out.target_fasta;
    if (!a || !b) {
      throw new Error("Choose a reference dataset or fill both FASTA boxes. Each sequence needs 60 to 200,000 letters.");
    }
    if (a && !a.startsWith(">")) throw new Error("surrogate FASTA must start with '>'");
    if (b && !b.startsWith(">")) throw new Error("target FASTA must start with '>'");
    return out;
  };
}

export function renderResult(host, result) {
  for (const c of result.charts) drawChart(host, c);
  for (const t of result.tables) {
    const d = el("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
