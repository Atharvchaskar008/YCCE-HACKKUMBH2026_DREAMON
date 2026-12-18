/** Coupled workbench panel: one click across all four stages. */
import { numberField, note, el } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

function fastaBox(host, label, hint, accept) {
  const wrap = el("label", "f");
  const s = el("span");
  s.appendChild(el("b", null, label));
  s.appendChild(document.createTextNode(" - " + hint));
  wrap.appendChild(s);
  const ta = el("textarea");
  ta.rows = 2;
  ta.placeholder = "leave empty to use the cached fixture";
  wrap.appendChild(ta);
  const file = el("input");
  file.type = "file";
  file.accept = accept;
  file.addEventListener("change", async () => {
    const f = file.files && file.files[0];
    if (!f) return;
    if (f.size > 8 * 1024 * 1024) { alert(`${f.name} exceeds the 8 MB cap`); return; }
    ta.value = await f.text();
  });
  wrap.appendChild(file);
  host.appendChild(wrap);
  return ta;
}

export function renderForm(host) {
  host.style.gridTemplateColumns = "1fr 1fr";
  F.surrogate_fasta = fastaBox(host, "Surrogate FASTA", "living relative", ".fasta,.fa,.fna,.txt");
  F.target_fasta = fastaBox(host, "Target FASTA", "endangered / extinct", ".fasta,.fa,.fna,.txt");
  F.genome_fasta = fastaBox(host, "Genome FASTA", "scanned for off-targets", ".fasta,.fa,.fna,.txt");
  F.delta_t = numberField(host, "delta_t", "Climate shock", 2.5,
    { min: 0, max: 10, step: 0.1, hint: "degrees C applied in stage 3" });
  F.founders = numberField(host, "founders", "Founders", 12, { min: 2, max: 500 });
  F.generations = numberField(host, "generations", "Generations", 50, { min: 1, max: 200 });
  F.replicates = numberField(host, "replicates", "Replicates", 20,
    { min: 2, max: 200, hint: "paired per arm; higher is slower" });
  F.multiplex_size = numberField(host, "multiplex_size", "Multiplex size", 4,
    { min: 1, max: 20 });

  note(host.parentElement,
    "Runs genomics, then CRISPR, then habitat at the stated shock, then the four-arm population "
    + "model - each stage consuming the previous stage's measured handoff. Typical run 9-12 s. "
    + "Open the stage ledger below the metrics to see exactly what each stage passed on.");

  return function readInputs() {
    const out = {
      surrogate_fasta: F.surrogate_fasta.value.trim(),
      target_fasta: F.target_fasta.value.trim(),
      genome_fasta: F.genome_fasta.value.trim(),
    };
    for (const k of ["delta_t", "founders", "generations", "replicates", "multiplex_size"]) {
      const v = Number(F[k].value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if ((out.surrogate_fasta && !out.target_fasta) || (out.target_fasta && !out.surrogate_fasta)) {
      throw new Error("supply BOTH ortholog sequences or neither");
    }
    return out;
  };
}

export function renderResult(host, result) {
  // stage ledger first - it is the story
  const ledger = result.tables.find((t) => t.id === "PL-T1");
  if (ledger) {
    const d = el("div");
    dataTable(d, ledger);
    host.appendChild(d);
  }
  const grids = result.charts.filter((c) => c.kind === "grid");
  const rest = result.charts.filter((c) => c.kind !== "grid");
  if (grids.length === 2) {
    const side = el("div");
    side.style.display = "grid";
    side.style.gridTemplateColumns = "repeat(auto-fit, minmax(300px, 1fr))";
    side.style.gap = "16px";
    side.style.marginTop = "14px";
    for (const g of grids) drawChart(side, g);
    host.appendChild(side);
  } else {
    for (const g of grids) drawChart(host, g);
  }
  for (const c of rest) drawChart(host, c);
  for (const t of result.tables) {
    if (t.id === "PL-T1") continue;
    const d = el("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
