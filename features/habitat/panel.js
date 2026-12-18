/** Habitat scenario panel. Contract: renderForm -> readInputs, renderResult. */
import { numberField, selectField } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

export function renderForm(host) {
  const F = {};
  const source = selectField(host, "climate_source", "Climate source", [
    ["synthetic", "Synthetic landscape"], ["worldclim", "Central India · WorldClim"],
    ["era5", "Central India · ERA5 (2023)"]], "synthetic");
  F.rows = numberField(host, "rows", "Grid rows", 24, { min: 4, max: 60 });
  F.cols = numberField(host, "cols", "Grid cols", 32, { min: 4, max: 60 });
  F.cell_km = numberField(host, "cell_km", "Cell size", 2, { min: 0.1, step: 0.1, hint: "km per side" });
  F.warming_c = numberField(host, "warming_c", "Warming stress", 2.5,
    { min: 0, max: 10, step: 0.1, hint: "degrees C added to every cell" });
  F.precip_change_pct = numberField(host, "precip_change_pct", "Precipitation change", -8,
    { min: -90, max: 90, step: 1, hint: "% under the stress scenario" });
  F.base_temp_c = numberField(host, "base_temp_c", "Sea-level temperature", 24,
    { min: -20, max: 50, step: 0.5, hint: "C before lapse rate" });
  F.temp_opt_c = numberField(host, "temp_opt_c", "Thermal optimum", 22,
    { min: -20, max: 50, step: 0.5, hint: "C, assumed not fitted" });
  F.temp_tolerance_c = numberField(host, "temp_tolerance_c", "Thermal tolerance", 4,
    { min: 0.25, max: 30, step: 0.25, hint: "C, gaussian width" });
  F.base_precip_mm = numberField(host, "base_precip_mm", "Baseline precipitation", 1100,
    { min: 0, step: 10, hint: "mm per year" });
  F.precip_min_mm = numberField(host, "precip_min_mm", "Precipitation floor", 700,
    { min: 0, step: 10, hint: "mm below which suitability is 0" });
  F.max_elev_m = numberField(host, "max_elev_m", "Max elevation", 900,
    { min: 0, step: 50, hint: "m, shapes generated terrain" });
  F.lapse_c_per_100m = numberField(host, "lapse_c_per_100m", "Lapse rate", 0.65,
    { min: 0, max: 2, step: 0.05, hint: "C per 100 m" });
  F.unsurveyed_pct = numberField(host, "unsurveyed_pct", "Unsurveyed cells", 8,
    { min: 0, max: 60, step: 1, hint: "% left UNKNOWN, not zero" });
  F.suitable_threshold = numberField(host, "suitable_threshold", "Suitability threshold", 0.5,
    { min: 0.01, max: 0.99, step: 0.01, hint: "counts as suitable at or above" });
  F.density_per_km2 = numberField(host, "density_per_km2", "Planning density", 0.05,
    { min: 0.0001, step: 0.01, hint: "individuals per suitable km2 (megafauna ~0.05)" });

  F.transfer_efficiency = numberField(host, "transfer_efficiency", "Transfer efficiency", 0.1,
    {min: 0, max: 1, step: 0.01});
  F.carbon_t_per_km2 = numberField(host, "carbon_t_per_km2", "Carbon (t/km²)", 11000,
    {min: 0, max: 1000000});
  source.onchange = () => {
    for (const key of ["rows", "cols", "cell_km", "base_temp_c", "base_precip_mm",
                       "max_elev_m", "lapse_c_per_100m", "unsurveyed_pct"]) {
      F[key].disabled = source.value !== "synthetic";
      F[key].parentElement.style.display = F[key].disabled ? "none" : "";
    }
  };

  return function readInputs() {
    const out = {climate_source: source.value};
    for (const [k, input] of Object.entries(F)) {
      if (input.disabled) continue;
      const v = Number(input.value);
      if (!Number.isFinite(v)) throw new Error(`${k} must be a number`);
      out[k] = v;
    }
    if (out.rows * out.cols > 2000) {
      throw new Error(
        `grid ${out.rows}x${out.cols} = ${out.rows * out.cols} cells exceeds the 2000-cell `
        + "prototype limit; reduce rows or cols");
    }
    if (out.precip_min_mm > out.base_precip_mm * 1.6) {
      throw new Error(
        `precipitation floor (${out.precip_min_mm} mm) is far above baseline rainfall `
        + `(${out.base_precip_mm} mm); every cell would score zero and the map would be empty`);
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
