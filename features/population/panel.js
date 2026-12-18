/** Population viability panel. Contract: renderForm -> readInputs, renderResult. */
import { numberField, note } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  F.founders = numberField(host, "founders", "Founders", 12,
    { min: 2, max: 10000, hint: "individuals at generation 0" });
  F.generations = numberField(host, "generations", "Generations", 50,
    { min: 1, max: 500, hint: "projection horizon" });
  F.replicates = numberField(host, "replicates", "Replicates", 200,
    { min: 2, max: 500, hint: "paired trajectories per scenario" });
  F.growth_rate = numberField(host, "growth_rate", "Growth rate", 1.25,
    { min: 1.0001, max: 5, step: 0.01, hint: "lambda per generation at low density" });
  F.carrying_capacity = numberField(host, "carrying_capacity", "Carrying capacity K", 60,
    { min: 2, hint: "baseline habitat ceiling" });
  F.managed_capacity = numberField(host, "managed_capacity", "Managed K", 120,
    { min: 2, hint: "habitat-management scenario ceiling" });
  F.allee = numberField(host, "allee", "Allee constant", 2,
    { min: 0, max: 1000, step: 0.5, hint: "mate-finding failure at small N; 0 disables" });
  F.sex_ratio = numberField(host, "sex_ratio", "Sex ratio", 0.5,
    { min: 0.05, max: 0.95, step: 0.01, hint: "proportion female, drives Ne" });
  F.survival_sd = numberField(host, "survival_sd", "Environmental SD", 0.18,
    { min: 0, max: 1, step: 0.01, hint: "year-to-year variability" });
  F.catastrophe_p = numberField(host, "catastrophe_p", "Catastrophe probability", 0.02,
    { min: 0, max: 0.5, step: 0.01, hint: "per generation" });
  F.catastrophe_severity = numberField(host, "catastrophe_severity", "Catastrophe severity", 0.5,
    { min: 0, max: 1, step: 0.05, hint: "fraction lost when one occurs" });
  F.quasi_extinction = numberField(host, "quasi_extinction", "Quasi-extinction N", 2,
    { min: 0, hint: "treated as functionally extinct at or below" });

  note(host.parentElement,
    "Non-molecular. This module reads no DNA sequences and models no genomic intervention. "
    + "Habitat management is represented purely as a higher carrying capacity and slightly "
    + "lower environmental variance.");

  return function readInputs() {
    const out = {};
    for (const [k, input] of Object.entries(F)) {
      const v = Number(input.value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if (out.quasi_extinction >= out.founders) {
      throw new Error(
        `quasi-extinction threshold (${out.quasi_extinction}) must be below founders `
        + `(${out.founders}), otherwise the run starts extinct`);
    }
    if (out.managed_capacity < out.carrying_capacity) {
      throw new Error(
        "managed K is below baseline K; that is a habitat-loss scenario, not management. "
        + "Set managed K at or above baseline K, or rename what you are testing.");
    }
    return out;
  };
}

export function renderResult(host, result) {
  for (const ch of result.charts) drawChart(host, ch);
  for (const t of result.tables) {
    const d = document.createElement("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
