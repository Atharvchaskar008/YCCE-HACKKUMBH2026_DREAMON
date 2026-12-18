/** Wildlife corridor & connectivity planner panel. */
import { numberField, selectField, fileField, note, readTextFile } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  F.rows = numberField(host, "rows", "Grid rows", 24, { min: 4, max: 60 });
  F.cols = numberField(host, "cols", "Grid cols", 32, { min: 4, max: 60 });
  F.warming_c = numberField(host, "warming_c", "Warming stress", 2.5,
    { min: 0, max: 10, step: 0.1, hint: "degrees C (+2.5 C shock)" });
  F.precip_change_pct = numberField(host, "precip_change_pct", "Precipitation change", -8,
    { min: -90, max: 90, step: 1, hint: "% under warming" });
  F.suitable_threshold = numberField(host, "suitable_threshold", "Suitability threshold", 0.5,
    { min: 0.01, max: 0.99, step: 0.01, hint: "patch inclusion cutoff" });
  F.resistance_power = numberField(host, "resistance_power", "Resistance exponent", 2.0,
    { min: 1.0, max: 4.0, step: 0.25, hint: "penalizes poor habitat" });
  F.slope_weight = numberField(host, "slope_weight", "Slope cost weight", 0.5,
    { min: 0, max: 5.0, step: 0.1, hint: "elevation climb penalty" });
  F.max_patches = numberField(host, "max_patches", "Top patches to link", 4,
    { min: 2, max: 8, step: 1, hint: "connected by Kruskal MST" });
  F.min_patch_cells = numberField(host, "min_patch_cells", "Min patch size", 3,
    { min: 1, max: 100, step: 1, hint: "cells to qualify as viable" });
  F.corridor_buffer = selectField(host, "corridor_buffer", "Corridor width", [
    ["0", "1-cell spine (minimum land)"],
    ["1", "Buffered (+1 surveyed flank)"],
  ], "0", "protected footprint");
  F.landscape_mode = selectField(host, "landscape_mode", "Landscape terrain", [
    ["sky_island", "Sky-island peaks (multi-patch +dT)"],
    ["habitat_coupled", "Exact habitat.py dual-ridge terrain"],
  ], "sky_island", "ignored if custom JSON uploaded");
  F.allow_diagonal = selectField(host, "allow_diagonal", "Movement model", [
    ["0", "4-way (cardinal only)"],
    ["1", "8-way (cardinal + diagonal)"],
  ], "0", "graph adjacency");
  F.custom_grid = fileField(host, "custom_grid", "Optional landscape JSON",
    "leave empty to couple directly to habitat (+dT)");

  note(host.parentElement,
    "Computes multi-source Dijkstra least-cost corridors + Kruskal MST across fragmented patches. "
    + "Unsurveyed cells (hatched) are hard barriers and never traversed.");

  return async function readInputs() {
    const out = {
      rows: Number(F.rows.value),
      cols: Number(F.cols.value),
      warming_c: Number(F.warming_c.value),
      precip_change_pct: Number(F.precip_change_pct.value),
      suitable_threshold: Number(F.suitable_threshold.value),
      resistance_power: Number(F.resistance_power.value),
      slope_weight: Number(F.slope_weight.value),
      max_patches: Number(F.max_patches.value),
      min_patch_cells: Number(F.min_patch_cells.value),
      corridor_buffer: Number(F.corridor_buffer.value),
      landscape_mode: F.landscape_mode.value,
      allow_diagonal: F.allow_diagonal.value === "1",
    };
    for (const [k, v] of Object.entries(out)) {
      if (typeof v === "number" && !Number.isFinite(v)) {
        throw new Error(`${k} must be a valid number`);
      }
    }
    if (out.rows * out.cols > 2000) {
      throw new Error(`grid ${out.rows}x${out.cols} exceeds 2000-cell prototype limit`);
    }
    const uploaded = await readTextFile(F.custom_grid);
    if (uploaded) {
      out.custom_grid_json = uploaded.text;
    }
    return out;
  };
}

export function renderResult(host, result) {
  const grids = result.charts.filter((c) => c.kind === "grid");
  const rest = result.charts.filter((c) => c.kind !== "grid");

  if (grids.length === 2) {
    const side = document.createElement("div");
    side.style.display = "grid";
    side.style.gridTemplateColumns = "repeat(auto-fit, minmax(300px, 1fr))";
    side.style.gap = "16px";
    for (const g of grids) drawChart(side, g);
    host.appendChild(side);
  } else {
    for (const g of grids) drawChart(host, g);
  }

  for (const c of rest) drawChart(host, c);
  for (const t of result.tables) {
    const d = document.createElement("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
