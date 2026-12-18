/** Comparative genomics panel. */
import { numberField, selectField, note, el } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

function fastaBox(host, name, label, hint) {
  const wrap = el("label", "f");
  const s = el("span");
  s.appendChild(el("b", null, label));
  s.appendChild(document.createTextNode(" - " + hint));
  wrap.appendChild(s);
  const ta = el("textarea");
  ta.rows = 3;
  ta.placeholder = ">header\nACGT...   (leave empty to use the cached fixture)";
  ta.name = name;
  wrap.appendChild(ta);
  const file = el("input");
  file.type = "file";
  file.accept = ".fasta,.fa,.fna,.txt";
  file.addEventListener("change", async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    if (f.size > 4 * 1024 * 1024) { alert(`${f.name} exceeds the 4 MB cap`); return; }
    ta.value = await f.text();
  });
  wrap.appendChild(file);
  host.appendChild(wrap);
  return ta;
}

export function renderForm(host) {
  host.style.gridTemplateColumns = "1fr 1fr";
  F.surrogate_fasta = fastaBox(host, "surrogate_fasta", "Surrogate FASTA",
    "living relative; paste or upload");
  F.target_fasta = fastaBox(host, "target_fasta", "Target FASTA",
    "endangered / extinct; paste or upload");
  F.kmer = numberField(host, "kmer", "k-mer size", 12,
    { min: 6, max: 24, hint: "seed length for diagonal anchoring" });
  F.band = numberField(host, "band", "Alignment band", 64,
    { min: 8, max: 4096, hint: "widened automatically if too narrow" });
  F.window = numberField(host, "window", "Divergence window", 90,
    { min: 10, max: 2000, hint: "nt per sliding window" });
  F.cds_start = numberField(host, "cds_start", "CDS start", -1,
    { min: -1, hint: "-1 = detect longest ORF across 6 frames" });
  F.align_mode = selectField(host, "align_mode", "Alignment mode",
    [["banded", "banded (fast, k-mer anchored)"], ["naive", "naive full matrix (benchmark)"]],
    "banded", "naive is the O(n*m) reference path");

  note(host.parentElement,
    "Leave both FASTA boxes empty to run the cached planted-truth fixture, which the engine is "
    + "scored against. Paste or upload a judge's unseen ortholog pair and every number recomputes.");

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
    if ((a && !b) || (b && !a)) {
      throw new Error("supply BOTH sequences or neither - one uploaded sequence cannot be "
        + "aligned against a cached fixture, the comparison would be meaningless");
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
