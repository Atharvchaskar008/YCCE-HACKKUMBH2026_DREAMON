/** Population genetic-rescue optimizer panel (four arms). */
import { numberField, note } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  F.founders = numberField(host, "founders", "Founders", 12,
    { min: 2, max: 500, hint: "individuals at generation 0" });
  F.generations = numberField(host, "generations", "Generations", 50,
    { min: 1, max: 200, hint: "50-100 is the graded range" });
  F.replicates = numberField(host, "replicates", "Replicates", 20,
    { min: 2, max: 200, hint: "paired per arm; 40+ is slower but tighter" });
  F.loci = numberField(host, "loci", "Diploid loci", 20,
    { min: 1, max: 200, hint: "tracked allele identities per individual" });
  F.deleterious_load = numberField(host, "deleterious_load", "Deleterious loci", 12,
    { min: 0, max: 200, hint: "from the genomics module" });
  F.carrying_capacity = numberField(host, "carrying_capacity", "K baseline", 120,
    { min: 4, hint: "from the habitat module" });
  F.k_warmed = numberField(host, "k_warmed", "K warmed", 0,
    { min: 0, hint: "Arm D; 0 = 70% of baseline" });
  F.thermal_stress = numberField(host, "thermal_stress", "Thermal stress", 0.12,
    { min: 0, max: 1, step: 0.01, hint: "Arm D fitness cost from habitat" });
  F.rescue_efficiency = numberField(host, "rescue_efficiency", "Rescue efficiency", 0.9778,
    { min: 0, max: 1, step: 0.0001, hint: "from the CRISPR module" });
  F.offtarget_penalty = numberField(host, "offtarget_penalty", "Off-target penalty", 0,
    { min: 0, max: 1, step: 0.001, hint: "recurring fitness cost from CRISPR" });
  F.rescue_generation = numberField(host, "rescue_generation", "Rescue at generation", 2,
    { min: 0, max: 200, hint: "when the edit is applied" });
  F.inbreeding_depression = numberField(host, "inbreeding_depression", "Inbreeding depression", 0.5,
    { min: 0, max: 12, step: 0.1, hint: "lethal equivalents; 3 is the mammalian median" });
  F.load_cost = numberField(host, "load_cost", "Load cost", 0.25,
    { min: 0, max: 2, step: 0.05, hint: "fitness cost per damaged-locus fraction" });
  F.growth_rate = numberField(host, "growth_rate", "Growth rate", 1.6,
    { min: 1.0001, max: 5, step: 0.05, hint: "lambda per generation at low density" });
  F.allee = numberField(host, "allee", "Allee constant", 1,
    { min: 0, max: 100, step: 0.5, hint: "mate-finding failure at small N; 0 disables" });
  F.sex_ratio = numberField(host, "sex_ratio", "Sex ratio", 0.5,
    { min: 0.1, max: 0.9, step: 0.01, hint: "proportion female, drives Ne" });
  F.survival_sd = numberField(host, "survival_sd", "Environmental SD", 0.18,
    { min: 0, max: 1, step: 0.01 });
  F.catastrophe_p = numberField(host, "catastrophe_p", "Catastrophe probability", 0.02,
    { min: 0, max: 0.5, step: 0.01 });
  F.catastrophe_severity = numberField(host, "catastrophe_severity", "Catastrophe severity", 0.5,
    { min: 0, max: 1, step: 0.05 });
  F.quasi_extinction = numberField(host, "quasi_extinction", "Quasi-extinction N", 2,
    { min: 0, hint: "functionally extinct at or below" });

  note(host.parentElement,
    "Four arms on shared RNG streams: A random mating (the mandatory baseline), B minimum-kinship "
    + "optimal contribution, C adds CRISPR allele rescue carrying its off-target cost, D runs C "
    + "under the warmed carrying capacity and thermal stress. Differences are attributable to the "
    + "intervention, not the replicate draw.");

  return function readInputs() {
    const out = {};
    for (const [k, input] of Object.entries(F)) {
      const v = Number(input.value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if (out.quasi_extinction >= out.founders) {
      throw new Error(`quasi-extinction threshold (${out.quasi_extinction}) must be below `
        + `founders (${out.founders}), otherwise the run starts extinct`);
    }
    if (out.deleterious_load > out.loci) {
      throw new Error(`deleterious loci (${out.deleterious_load}) cannot exceed total loci `
        + `(${out.loci}) - raise loci or lower the load`);
    }
    if (out.k_warmed && out.k_warmed > out.carrying_capacity) {
      throw new Error("warmed K is above baseline K; warming that improves habitat is possible "
        + "but then Arm D is not a stress test - set it at or below baseline");
    }
    return out;
  };
}

export function renderResult(host, result) {
  for (const c of result.charts) drawChart(host, c);
  for (const t of result.tables) {
    const d = document.createElement("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
