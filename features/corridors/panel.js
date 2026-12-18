/** Reconnect habitats. Plain controls up top; the full model lives in app.js advanced. */
import { numberField, note } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  F.rows = numberField(host, "rows", "Grid rows", 18, { min: 4, max: 60 });
  F.cols = numberField(host, "cols", "Grid cols", 24, { min: 4, max: 60 });
  F.cell_km = numberField(host, "cell_km", "Cell size", 2, { min: 0.1, step: 0.1, hint: "km per side" });
  F.suitable_threshold = numberField(host, "suitable_threshold", "Suitability threshold", 0.55,
    { min: 0.01, max: 0.99, step: 0.01, hint: "counts as habitat at or above" });
  F.corridor_min_hsi = numberField(host, "corridor_min_hsi", "Compatibility floor", 0.25,
    { min: 0, max: 0.98, step: 0.01, hint: "a corridor cell must score at least this" });
  F.max_corridors = numberField(host, "max_corridors", "Corridors to plan", 3,
    { min: 1, max: 12, step: 1, hint: "cheapest first" });
  F.unsurveyed_pct = numberField(host, "unsurveyed_pct", "Unsurveyed cells", 8,
    { min: 0, max: 60, step: 1, hint: "% left unknown; never routed through" });
  F.base_precip_mm = numberField(host, "base_precip_mm", "Baseline rainfall", 1100,
    { min: 0, step: 10, hint: "mm per year" });
  F.precip_min_mm = numberField(host, "precip_min_mm", "Rainfall floor", 700,
    { min: 0, step: 10, hint: "mm below which suitability is 0" });

  note(host.parentElement,
    "A corridor is only offered when every cell on it already scores at or above the "
    + "compatibility floor. Unsurveyed ground is never routed through.");

  return function readInputs() {
    const out = {};
    for (const [k, input] of Object.entries(F)) {
      const v = Number(input.value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if (out.rows * out.cols > 2000) {
      throw new Error(`grid ${out.rows}x${out.cols} exceeds the 2000-cell prototype limit`);
    }
    if (out.corridor_min_hsi >= out.suitable_threshold) {
      throw new Error(
        `the compatibility floor (${out.corridor_min_hsi}) must sit below the suitability `
        + `threshold (${out.suitable_threshold}), or there is no ground left to restore`);
    }
    return out;
  };
}

export function renderResult(host, result) {
  const grids = result.charts.filter((c) => c.kind === "grid");
  const rest = result.charts.filter((c) => c.kind !== "grid");
  const side = document.createElement("div");
  side.className = "map-pair";
  for (const g of grids) drawChart(side, g);
  host.appendChild(side);
  for (const c of rest) drawChart(host, c);
  for (const t of result.tables) {
    const d = document.createElement("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
