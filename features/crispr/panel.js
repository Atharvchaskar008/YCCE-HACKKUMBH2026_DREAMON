/** Multiplex CRISPR safety panel. */
import { numberField, selectField, note, el } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  const wrap = el("label", "f");
  const s = el("span");
  s.appendChild(el("b", null, "Genome / locus FASTA"));
  s.appendChild(document.createTextNode(" - scanned for PAM sites and off-targets"));
  wrap.appendChild(s);
  const ta = el("textarea");
  ta.name = "genome_fasta";
  ta.rows = 3;
  ta.placeholder = ">header\nACGT...   (leave empty to use the cached genome with planted decoys)";
  wrap.appendChild(ta);
  const file = el("input");
  file.type = "file";
  file.accept = ".fasta,.fa,.fna,.txt";
  file.addEventListener("change", async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    if (f.size > 8 * 1024 * 1024) { alert(`${f.name} exceeds the 8 MB cap`); return; }
    ta.value = await f.text();
  });
  wrap.appendChild(file);
  host.appendChild(wrap);
  F.genome_fasta = ta;

  const gw = el("label", "f");
  const gs = el("span");
  gs.appendChild(el("b", null, "Guides"));
  gs.appendChild(document.createTextNode(" - 20 nt each, comma or space separated; empty = auto"));
  gw.appendChild(gs);
  const gta = el("textarea");
  gta.name = "guides";
  gta.rows = 2;
  gta.placeholder = "GACCTGGTACCAGTTGCGAT, TTGCCAAGGTCGATACCGTA";
  gw.appendChild(gta);
  host.appendChild(gw);
  F.guides = gta;

  F.pam = selectField(host, "pam", "PAM",
    [["NGG", "NGG (SpCas9)"], ["NG", "NG (SpCas9-NG)"], ["NGA", "NGA (VQR)"],
     ["TTTV", "TTTV (Cas12a)"]], "NGG", "scanned on both strands");
  F.max_mismatches = numberField(host, "max_mismatches", "Max mismatches", 4,
    { min: 0, max: 6, hint: "off-target search budget" });
  F.seed_blocks = selectField(host, "seed_blocks", "Seed blocks",
    [["2", "2"], ["4", "4"], ["5", "5"], ["10", "10"]], "5",
    "pigeonhole blocks; lossless up to blocks-1 mismatches");
  F.scan_mode = selectField(host, "scan_mode", "Scan mode",
    [["index", "k-mer seed index (fast)"], ["exhaustive", "exhaustive (reference)"]],
    "index", "both return identical hits; benchmark proves it");
  F.multiplex_size = numberField(host, "multiplex_size", "Multiplex size", 4,
    { min: 1, max: 20, hint: "target number of guides" });
  F.specificity_floor = numberField(host, "specificity_floor", "Specificity floor", 0.5,
    { min: 0.01, max: 1, step: 0.01, hint: "below this a guide is HIGH risk" });

  note(host.parentElement,
    "Scores are transparent reimplementations of the published model FORM with declared weights - "
    + "they are not Doench Rule Set 2 or the published CFD matrix, and must not be quoted as such. "
    + "A guide with any off-target within 2 mismatches is flagged HIGH regardless of its aggregate.");

  return function readInputs() {
    const out = {
      genome_fasta: F.genome_fasta.value.trim(),
      guides: F.guides.value.trim(),
      pam: F.pam.value,
      scan_mode: F.scan_mode.value,
      seed_blocks: Number(F.seed_blocks.value),
    };
    for (const k of ["max_mismatches", "multiplex_size", "specificity_floor"]) {
      const v = Number(F[k].value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if (out.guides) {
      for (const g of out.guides.split(/[,\s]+/).filter(Boolean)) {
        if (!/^[ACGTacgt]{20}$/.test(g)) {
          throw new Error(`guide "${g}" must be exactly 20 nt of A/C/G/T (got ${g.length})`);
        }
      }
    }
    if (out.scan_mode === "index" && out.max_mismatches > out.seed_blocks - 1) {
      throw new Error(
        `seed_blocks=${out.seed_blocks} is lossless only to ${out.seed_blocks - 1} mismatches, `
        + `but max_mismatches=${out.max_mismatches}. Raise seed blocks or use exhaustive.`);
    }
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
