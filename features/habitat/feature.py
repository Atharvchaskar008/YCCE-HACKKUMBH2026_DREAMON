"""
Local spatial habitat scenario with a climate stress test.

Builds (or accepts) a local grid of cells carrying elevation, mean temperature
and annual precipitation, scores habitat suitability per cell, then recomputes
the same grid under a temperature stress (default +2.5 C) and reports a matched
before/after comparison.

Honesty rules enforced here:
  * cells with no survey data stay `None` and are reported as UNKNOWN, never as
    a loss and never as zero;
  * every suitability weight is declared as an ASSUMPTION, not a source;
  * the pipeline takes food- and space-limited K from the habitat handoff.
"""
from shared.eligibility import landscape_criteria, record_landscape
from shared.sensitivity import sweep, table as _sens_table, tornado_chart
import math
import random

from features.trophic.feature import compare
from features.habitat import climate
from features.habitat.conservation import add_context

MAX_SIDE = 60


def _num(payload, key, default, lo, hi, cast=float):
    raw = payload.get(key, default)
    if raw is None or raw == "":
        raw = default
    try:
        val = cast(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a number, got {raw!r}")
    if not (lo <= val <= hi):
        raise ValueError(f"{key} must be between {lo} and {hi}, got {val}")
    return val


def _parse(payload):
    source = payload.get("climate_source", "synthetic")
    if source not in ("synthetic", "worldclim", "era5"):
        raise ValueError("climate_source must be synthetic, worldclim or era5")
    if source != "synthetic":
        payload = {**payload, "rows": 12, "cols": 16, "cell_km": 30, "unsurveyed_pct": 0}
    cfg = {
        "climate_source": source,
        "rows": _num(payload, "rows", 24, 4, MAX_SIDE, int),
        "cols": _num(payload, "cols", 32, 4, MAX_SIDE, int),
        "cell_km": _num(payload, "cell_km", 2.0, 0.1, 100.0),
        "warming_c": _num(payload, "warming_c", 2.5, 0.0, 10.0),
        "base_temp_c": _num(payload, "base_temp_c", 24.0, -20.0, 50.0),
        "temp_opt_c": _num(payload, "temp_opt_c", 22.0, -20.0, 50.0),
        "temp_tolerance_c": _num(payload, "temp_tolerance_c", 4.0, 0.25, 30.0),
        "precip_min_mm": _num(payload, "precip_min_mm", 700.0, 0.0, 10000.0),
        "base_precip_mm": _num(payload, "base_precip_mm", 1100.0, 0.0, 10000.0),
        "precip_change_pct": _num(payload, "precip_change_pct", -8.0, -90.0, 90.0),
        "lapse_c_per_100m": _num(payload, "lapse_c_per_100m", 0.65, 0.0, 2.0),
        "max_elev_m": _num(payload, "max_elev_m", 900.0, 0.0, 9000.0),
        "unsurveyed_pct": _num(payload, "unsurveyed_pct", 8.0, 0.0, 60.0),
        "suitable_threshold": _num(payload, "suitable_threshold", 0.5, 0.01, 0.99),
        "density_per_km2": _num(payload, "density_per_km2", 0.05, 0.0001, 100.0),
        "transfer_efficiency": _num(payload, "transfer_efficiency", 0.10, 0, 1),
        "predator_share": _num(payload, "predator_share", 0.003, 0, 1),
        "predator_need_t_year": _num(payload, "predator_need_t_year", 1, 1e-6, 1e6),
        "carbon_t_per_km2": _num(payload, "carbon_t_per_km2", 11000.0, 0.0, 1e6),
        "min_viable_patch_km2": _num(payload, "min_viable_patch_km2", 40.0, 0.0, 1e6),
        "seed": int(payload.get("seed", 20260101)),
    }
    if cfg["rows"] * cfg["cols"] > 2000:
        raise ValueError(
            f"grid {cfg['rows']}x{cfg['cols']} = {cfg['rows'] * cfg['cols']} cells exceeds "
            "the 2000-cell prototype limit; reduce rows or cols")
    return cfg


def _terrain(cfg):
    """Deterministic synthetic terrain. Clearly labelled as generated, not surveyed."""
    rng = random.Random(f"{cfg['seed']}|terrain")
    rows, cols = cfg["rows"], cfg["cols"]
    # two smooth ridges plus seeded noise, so the map has structure a human can read
    cells = []
    for r in range(rows):
        line = []
        for c in range(cols):
            fr, fc = r / max(1, rows - 1), c / max(1, cols - 1)
            ridge = (math.sin(fc * math.pi * 1.4) * 0.6
                     + math.cos(fr * math.pi * 1.1) * 0.4)
            elev = max(0.0, (ridge * 0.5 + 0.5) * cfg["max_elev_m"]
                       + rng.uniform(-40, 40))
            wet = cfg["base_precip_mm"] * (0.75 + 0.5 * (1.0 - fr)) \
                + rng.uniform(-60, 60)
            surveyed = rng.random() * 100.0 >= cfg["unsurveyed_pct"]
            line.append({"elev": round(elev, 1), "precip": round(max(0.0, wet), 1),
                         "surveyed": surveyed})
        cells.append(line)
    return cells


def _temp(cell, cfg, warming):
    """Temperature from base lapse rate plus the scenario's warming offset."""
    if "temp" in cell:
        return cell["temp"] + warming
    return (cfg["base_temp_c"]
            - (cell["elev"] / 100.0) * cfg["lapse_c_per_100m"]
            + warming)


def _suitability(cell, cfg, warming, precip_scale):
    """0..1 suitability, or None when the cell was never surveyed."""
    if not cell["surveyed"] or cell["precip"] in (None, "unknown"):
        return None
    if cell.get("temp", cell["elev"]) in (None, "unknown"):
        return None
    t = _temp(cell, cfg, warming)
    # Gaussian thermal response around the optimum
    z = (t - cfg["temp_opt_c"]) / cfg["temp_tolerance_c"]
    thermal = math.exp(-0.5 * z * z)
    # saturating water response, hard floor at the stated minimum
    p = cell["precip"] * precip_scale
    water = 0.0 if p < cfg["precip_min_mm"] else min(
        1.0, (p - cfg["precip_min_mm"]) / max(1.0, cfg["precip_min_mm"]))
    return round(thermal * (0.35 + 0.65 * water), 4)


def _patches(grid, rows, cols, thresh):
    """
    Connected components of suitable cells (4-neighbour). Returns patch sizes.
    Unknown cells are barriers, not habitat - they never join a patch.
    """
    seen = [[False] * cols for _ in range(rows)]
    sizes = []
    for r0 in range(rows):
        for c0 in range(cols):
            v = grid[r0][c0]
            if seen[r0][c0] or v is None or v < thresh:
                continue
            stack, n = [(r0, c0)], 0
            seen[r0][c0] = True
            while stack:
                r, c = stack.pop()
                n += 1
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < rows and 0 <= cc < cols and not seen[rr][cc]:
                        w = grid[rr][cc]
                        if w is not None and w >= thresh:
                            seen[rr][cc] = True
                            stack.append((rr, cc))
            sizes.append(n)
    return sorted(sizes, reverse=True)


def _edge_cells(grid, rows, cols, thresh):
    """Suitable cells touching a non-suitable or unknown neighbour: edge exposure."""
    n = 0
    for r in range(rows):
        for c in range(cols):
            v = grid[r][c]
            if v is None or v < thresh:
                continue
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                rr, cc = r + dr, c + dc
                if not (0 <= rr < rows and 0 <= cc < cols):
                    n += 1
                    break
                w = grid[rr][cc]
                if w is None or w < thresh:
                    n += 1
                    break
    return n


def scenario(payload):
    cfg = _parse(payload)
    source = cfg["climate_source"]
    if source == "synthetic":
        terrain = _terrain(cfg)
    else:
        terrain, agreement = climate.central_india(source)
    rows, cols = cfg["rows"], cfg["cols"]
    cell_area = cfg["cell_km"] ** 2

    before, after = [], []
    for r in range(rows):
        before.append([_suitability(terrain[r][c], cfg, 0.0, 1.0) for c in range(cols)])
        after.append([_suitability(terrain[r][c], cfg, cfg["warming_c"],
                                   1.0 + cfg["precip_change_pct"] / 100.0)
                      for c in range(cols)])

    def cells(grid, warming, rain_scale):
        for row, scores in zip(terrain, grid):
            for cell, hsi in zip(row, scores):
                if hsi is not None:
                    yield _temp(cell, cfg, warming), cell["precip"] * rain_scale, hsi, cell_area

    food = compare(cells(before, 0, 1),
                   cells(after, cfg["warming_c"], 1 + cfg["precip_change_pct"] / 100), cfg)
    if source == "synthetic":
        food["assumptions"].append(f"Synthetic {rows}x{cols} terrain, seed {cfg['seed']}.")
    else:
        food["assumptions"].append(
            f"Central India, {climate.SOURCES[source]}. Approximate 30 km square cells. "
            "Local temperatures are used directly without a second elevation correction.")
        food["metrics"].extend(agreement)
        food["citations"].extend(climate.CITATIONS)
        food["limitations"].append(
            "WorldClim normals and ERA5 2023 cover different periods. Paired differences "
            "describe climate inputs and cannot establish habitat model accuracy.")
    default_species = "tiger" if source != "synthetic" else None
    add_context(food, payload.get("species_id", default_species))
    return cfg, before, after, food


def run(payload: dict) -> dict:
    audit = landscape_criteria()
    audit.exclude("HA-stressed", "Exclude scored cells below the stressed area threshold.",
                  "After climate change the same threshold defines remaining habitat.", "cells")

    cfg, before, after, food = scenario(payload)
    rows, cols = cfg["rows"], cfg["cols"]
    cell_area = cfg["cell_km"] ** 2
    thresh = cfg["suitable_threshold"]
    total_cells = rows * cols
    unknown_cells = sum(1 for r in range(rows) for c in range(cols) if before[r][c] is None)
    known_cells = total_cells - unknown_cells
    if known_cells == 0:
        raise ValueError(
            f"every one of {total_cells} cells is unsurveyed at unsurveyed_pct="
            f"{cfg['unsurveyed_pct']}; nothing can be scored")

    def tally(grid):
        vals = [grid[r][c] for r in range(rows) for c in range(cols) if grid[r][c] is not None]
        suitable = [v for v in vals if v >= thresh]
        return {
            "mean": round(sum(vals) / len(vals), 4),
            "suitable_cells": len(suitable),
            "suitable_km2": round(len(suitable) * cell_area, 2),
            "mean_suitable": round(sum(suitable) / len(suitable), 4) if suitable else "unknown",
        }

    b, a = tally(before), tally(after)
    record_landscape(audit, total_cells, unknown_cells, b["suitable_cells"])
    audit.record("HA-stressed", removed=known_cells - a["suitable_cells"])

    # per-cell transition classes, computed only where BOTH states are known
    gained = lost = held = never = 0
    for r in range(rows):
        for c in range(cols):
            vb, va = before[r][c], after[r][c]
            if vb is None or va is None:
                continue
            sb, sa = vb >= thresh, va >= thresh
            if sb and sa:
                held += 1
            elif sb and not sa:
                lost += 1
            elif not sb and sa:
                gained += 1
            else:
                never += 1

    # ---- fragmentation and connectivity
    pb = _patches(before, rows, cols, thresh)
    pa = _patches(after, rows, cols, thresh)
    eb = _edge_cells(before, rows, cols, thresh)
    ea = _edge_cells(after, rows, cols, thresh)

    def frag(sizes, edges, tally_):
        tot = sum(sizes)
        return {
            "patches": len(sizes),
            "largest_km2": round((sizes[0] if sizes else 0) * cell_area, 2),
            "mean_km2": round(tot / len(sizes) * cell_area, 2) if sizes else "unknown",
            "connectivity": round(sizes[0] / tot, 4) if tot else "unknown",
            "edge_ratio": round(edges / tot, 4) if tot else "unknown",
            "viable_patches": sum(1 for z in sizes if z * cell_area >= cfg["min_viable_patch_km2"]),
        }

    fb, fa = frag(pb, eb, b), frag(pa, ea, a)

    # ---- carbon storage, weighted by HSI
    def ecology(grid, tally_):
        tot_hsi = sum(grid[r][c] for r in range(rows) for c in range(cols)
                      if grid[r][c] is not None and grid[r][c] >= thresh)
        carbon = tot_hsi * cell_area * cfg["carbon_t_per_km2"]
        return {"hsi_area": round(tot_hsi * cell_area, 2),
                "carbon_mt": round(carbon / 1e6, 3)}

    eb2, ea2 = ecology(before, b), ecology(after, a)

    def capacity(tally_, f, food_k):
        if not tally_["suitable_cells"]:
            return 0
        space_k = tally_["suitable_km2"] * cfg["density_per_km2"]
        return round(min(space_k, food_k) * f["connectivity"])

    k_before = capacity(b, fb, food["handoff"]["food_k_baseline"])
    k_after = capacity(a, fa, food["handoff"]["food_k_warmed"])
    thermal_stress = round(max(0.0, min(1.0, (b["mean"] - a["mean"]) / max(1e-9, b["mean"]))), 4)
    d_km2 = round(a["suitable_km2"] - b["suitable_km2"], 2)
    pct = (d_km2 / b["suitable_km2"] * 100.0) if b["suitable_km2"] else None

    if lost == 0 and gained == 0:
        headline = (f"A +{cfg['warming_c']:g} C stress changed no cell's suitability class at "
                    f"threshold {thresh}. Reported as no detected change, not as resilience.")
    elif d_km2 < 0:
        headline = (f"A +{cfg['warming_c']:g} C stress removed {abs(d_km2):g} km2 of suitable "
                    f"habitat ({abs(pct):.1f}% of baseline): {lost} cells lost, {gained} gained, "
                    f"{unknown_cells} cells unknown and excluded from both counts.")
    else:
        headline = (f"A +{cfg['warming_c']:g} C stress changed suitable habitat by "
                    f"{d_km2:+g} km2. {lost} cells lost and {gained} gained.")

    cites = [
        {"id": "HA-S1", "kind": "assumption", "label": "Terrain is GENERATED, not surveyed",
         "value": f"{rows}x{cols} grid, {cfg['cell_km']:g} km cells, seed {cfg['seed']}",
         "detail": "Elevation and precipitation come from a deterministic seeded generator, "
                   "not from any real survey, DEM or weather station. Replace with real raster "
                   "input before any field use."},
        {"id": "HA-S2", "kind": "assumption", "label": "Thermal response",
         "value": f"gaussian, optimum {cfg['temp_opt_c']:g} C, tolerance {cfg['temp_tolerance_c']:g} C",
         "detail": "Shape and width are chosen parameters, not fitted to any species' measured "
                   "thermal performance curve."},
        {"id": "HA-S3", "kind": "assumption", "label": "Water response",
         "value": f"zero below {cfg['precip_min_mm']:g} mm, saturating above",
         "detail": "Hard precipitation floor then a linear saturating term. A simplification."},
        {"id": "HA-S4", "kind": "assumption", "label": "Suitability composition",
         "value": "suitability = thermal * (0.35 + 0.65 * water)",
         "detail": "The 0.35 floor means temperature alone can never fully compensate for "
                   "drought. The weights are declared, not derived."},
        {"id": "HA-S5", "kind": "input", "label": "Lapse rate",
         "value": f"{cfg['lapse_c_per_100m']:g} C per 100 m",
         "detail": "Standard environmental lapse rate applied to generated elevation."},
        {"id": "HA-S6", "kind": "input", "label": "Climate stress scenario",
         "value": f"+{cfg['warming_c']:g} C, precipitation {cfg['precip_change_pct']:+g}%",
         "detail": "Applied uniformly to every cell. Real warming is not spatially uniform; "
                   "this is a stress test, not a downscaled climate projection."},
        {"id": "HA-S7", "kind": "computation", "label": "Suitable-area accounting",
         "value": f"cells with suitability >= {thresh}, each {cell_area:g} km2",
         "detail": f"{known_cells} of {total_cells} cells scored; {unknown_cells} unsurveyed "
                   "cells are excluded from every area figure rather than counted as zero."},
        {"id": "HA-S8", "kind": "computation", "label": "Transition classes",
         "value": f"held {held}, lost {lost}, gained {gained}, never suitable {never}",
         "detail": "Computed only where both the baseline and the stressed state are known."},
        {"id": "HA-S9", "kind": "assumption", "label": "Density conversion",
         "value": f"{cfg['density_per_km2']:g} individuals per suitable km2",
         "detail": "Area times density sets a ceiling on food-limited K."},
        {"id": "HA-S11", "kind": "computation", "label": "Fragmentation and connectivity",
         "value": f"4-neighbour connected components; baseline {fb['patches']} patches, "
                  f"warmed {fa['patches']}",
         "detail": "Connectivity is the share of suitable habitat inside the largest patch. "
                   "Effective K scales the smaller of food and space capacities by this share."},
        {"id": "HA-S12", "kind": "assumption", "label": "Ecosystem carbon",
         "value": f"{cfg['carbon_t_per_km2']:g} t C per km2 at HSI 1.0, scaled linearly by HSI",
         "detail": "A declared planning figure for a vegetated tropical/subtropical landscape. "
                   "Not measured, and not a carbon-credit calculation."},
        {"id": "HA-S13", "kind": "computation", "label": "Thermal survival stress",
         "value": f"(mean HSI baseline - mean HSI warmed) / mean HSI baseline = {thermal_stress}",
         "detail": "Handed to the population module as the Arm D fitness cost."},
        {"id": "HA-S10", "kind": "input", "label": "Seed",
         "value": str(cfg["seed"]),
         "detail": "Terrain generation and unsurveyed-cell placement derive from this seed only."},
    ]

    synthetic = cfg["climate_source"] == "synthetic"
    if not synthetic:
        cites = [c for c in cites if c["id"] not in ("HA-S1", "HA-S5", "HA-S10")]
        cites.insert(0, {"id": "HA-S1", "kind": "record", "label": "Central India grid",
                         "value": climate.SOURCES[cfg["climate_source"]],
                         "detail": "192 cells at 0.3 degree spacing. See real_data/inputdata.md."})
    metrics = [
        {"id": "HA-M1", "label": "Suitable habitat - baseline",
         "value": b["suitable_km2"], "unit": "km2", "kind": "count",
         "note": f"{b['suitable_cells']} of {known_cells} scored cells",
         "cites": ["HA-S7", "HA-S1"]},
        {"id": "HA-M2", "label": f"Suitable habitat - +{cfg['warming_c']:g} C",
         "value": a["suitable_km2"], "unit": "km2", "kind": "count",
         "note": f"{a['suitable_cells']} of {known_cells} scored cells",
         "cites": ["HA-S7", "HA-S6"]},
        {"id": "HA-M3", "label": "Change in suitable habitat",
         "value": d_km2, "unit": "km2", "kind": "count",
         "note": "unknown" if pct is None else f"{pct:+.1f}% of baseline",
         "cites": ["HA-S7", "HA-S6"]},
        {"id": "HA-M4", "label": "Cells that lost suitability",
         "value": lost, "unit": "cells", "kind": "count",
         "note": "both states known; distinct from unknown cells",
         "cites": ["HA-S8"]},
        {"id": "HA-M5", "label": "Cells never surveyed",
         "value": unknown_cells, "unit": "cells", "kind": "count",
         "note": "excluded from all area totals; NOT counted as habitat loss",
         "cites": ["HA-S7", "HA-S1"]},
        {"id": "HA-M6", "label": "Mean suitability - baseline",
         "value": b["mean"], "unit": "0-1", "kind": "index", "cites": ["HA-S4"]},
        {"id": "HA-M7", "label": f"Mean suitability - +{cfg['warming_c']:g} C",
         "value": a["mean"], "unit": "0-1", "kind": "index", "cites": ["HA-S4", "HA-S6"]},
        {"id": "HA-M8", "label": "Effective K - baseline", "value": k_before,
         "unit": "individuals", "kind": "count",
         "note": "min(food K, area x density) x connectivity",
         "cites": ["HA-S9", "HA-S11", "TR-S1", "TR-S2", "TR-S3", "TR-S4"]},
        {"id": "HA-M9", "label": f"Effective K - +{cfg['warming_c']:g} C", "value": k_after,
         "unit": "individuals", "kind": "count",
         "note": f"{k_after - k_before:+d} vs baseline; carried into the population module",
         "cites": ["HA-S9", "HA-S11", "TR-S1", "TR-S2", "TR-S3", "TR-S4"]},
        {"id": "HA-M10", "label": "Habitat patches - baseline", "value": fb["patches"],
         "unit": "patches", "kind": "count",
         "note": f"{fb['viable_patches']} above {cfg['min_viable_patch_km2']:g} km2",
         "cites": ["HA-S11"]},
        {"id": "HA-M11", "label": f"Habitat patches - +{cfg['warming_c']:g} C",
         "value": fa["patches"], "unit": "patches", "kind": "count",
         "note": f"{fa['viable_patches']} viable; fragmentation rises as patches split",
         "cites": ["HA-S11"]},
        {"id": "HA-M12", "label": "Connectivity - baseline", "value": fb["connectivity"],
         "unit": "0-1", "kind": "index",
         "note": "share of suitable habitat inside the largest connected patch",
         "cites": ["HA-S11"]},
        {"id": "HA-M13", "label": f"Connectivity - +{cfg['warming_c']:g} C",
         "value": fa["connectivity"], "unit": "0-1", "kind": "index", "cites": ["HA-S11"]},
        {"id": "HA-M14", "label": "Ecosystem carbon - baseline", "value": eb2["carbon_mt"],
         "unit": "Mt C", "kind": "count", "note": "HSI-weighted area x carbon density",
         "cites": ["HA-S12"]},
        {"id": "HA-M15", "label": f"Ecosystem carbon - +{cfg['warming_c']:g} C",
         "value": ea2["carbon_mt"], "unit": "Mt C", "kind": "count",
         "note": f"{ea2['carbon_mt'] - eb2['carbon_mt']:+.3f} Mt C", "cites": ["HA-S12"]},
        {"id": "HA-M16", "label": "Thermal survival stress", "value": thermal_stress,
         "unit": "0-1", "kind": "risk",
         "note": "relative mean-HSI loss; applied as a fitness cost in population Arm D",
         "cites": ["HA-S13"]},
    ]

    tables = [
        {"id": "HA-T3", "label": "Fragmentation, connectivity and ecosystem services",
         "columns": ["quantity", "baseline", f"+{cfg['warming_c']:g} C", "change"],
         "rows": [
             ["Habitat patches", fb["patches"], fa["patches"], f"{fa['patches'] - fb['patches']:+d}"],
             [f"Viable patches (>= {cfg['min_viable_patch_km2']:g} km2)",
              fb["viable_patches"], fa["viable_patches"],
              f"{fa['viable_patches'] - fb['viable_patches']:+d}"],
             ["Largest patch (km2)", fb["largest_km2"], fa["largest_km2"],
              f"{fa['largest_km2'] - fb['largest_km2']:+g}"],
             ["Mean patch size (km2)", fb["mean_km2"], fa["mean_km2"],
              "unknown" if "unknown" in (fb["mean_km2"], fa["mean_km2"])
              else f"{fa['mean_km2'] - fb['mean_km2']:+g}"],
             ["Connectivity (largest patch share)", fb["connectivity"], fa["connectivity"],
              "unknown" if "unknown" in (fb["connectivity"], fa["connectivity"])
              else f"{fa['connectivity'] - fb['connectivity']:+.4f}"],
             ["Edge exposure ratio", fb["edge_ratio"], fa["edge_ratio"],
              "unknown" if "unknown" in (fb["edge_ratio"], fa["edge_ratio"])
              else f"{fa['edge_ratio'] - fb['edge_ratio']:+.4f}"],
             ["HSI-weighted area (km2)", eb2["hsi_area"], ea2["hsi_area"],
              f"{ea2['hsi_area'] - eb2['hsi_area']:+g}"],
             ["Ecosystem carbon (Mt C)", eb2["carbon_mt"], ea2["carbon_mt"],
              f"{ea2['carbon_mt'] - eb2['carbon_mt']:+.3f}"],
             ["Effective carrying capacity K", k_before, k_after, f"{k_after - k_before:+d}"],
         ],
         "note": "Patches are 4-neighbour connected components of suitable cells. Unknown cells "
                 "act as barriers, never as habitat."},
        {"id": "HA-T1", "label": f"Matched before / after at +{cfg['warming_c']:g} C",
         "columns": ["quantity", "baseline", f"+{cfg['warming_c']:g} C", "change"],
         "rows": [
             ["Suitable cells", b["suitable_cells"], a["suitable_cells"],
              f"{a['suitable_cells'] - b['suitable_cells']:+d}"],
             ["Suitable area (km2)", b["suitable_km2"], a["suitable_km2"], f"{d_km2:+g}"],
             ["Mean suitability (all scored cells)", b["mean"], a["mean"],
              f"{a['mean'] - b['mean']:+.4f}"],
             ["Mean suitability (suitable cells only)", b["mean_suitable"], a["mean_suitable"],
              "unknown" if "unknown" in (b["mean_suitable"], a["mean_suitable"])
              else f"{a['mean_suitable'] - b['mean_suitable']:+.4f}"],
             ["Suggested K", k_before, k_after, f"{k_after - k_before:+d}"],
             ["Cells scored", known_cells, known_cells, "0"],
             ["Cells unknown (unsurveyed)", unknown_cells, unknown_cells, "0"],
         ],
         "note": "Unknown cells are excluded from every figure above rather than treated as zero."},
        {"id": "HA-T2", "label": "Per-cell transitions (both states known only)",
         "columns": ["transition", "cells", "share of scored cells"],
         "rows": [
             ["Suitable, stayed suitable", held, f"{held / known_cells * 100:.1f}%"],
             ["Suitable, became unsuitable (LOST)", lost, f"{lost / known_cells * 100:.1f}%"],
             ["Unsuitable, became suitable (GAINED)", gained, f"{gained / known_cells * 100:.1f}%"],
             ["Unsuitable in both states", never, f"{never / known_cells * 100:.1f}%"],
             ["Unknown in at least one state", unknown_cells,
              f"{unknown_cells / total_cells * 100:.1f}% of all cells"],
         ]},
    ]

    charts = [
        {"id": "HA-C1", "kind": "grid", "label": "Baseline habitat suitability",
         "series": [{"name": "baseline", "rows": rows, "cols": cols,
                     "value_label": "suitability", "domain": [0, 1],
                     "cells": [[r, c, before[r][c]] for r in range(rows) for c in range(cols)]}]},
        {"id": "HA-C2", "kind": "grid",
         "label": f"Habitat suitability under +{cfg['warming_c']:g} C",
         "series": [{"name": "stressed", "rows": rows, "cols": cols,
                     "value_label": "suitability", "domain": [0, 1],
                     "cells": [[r, c, after[r][c]] for r in range(rows) for c in range(cols)]}]},
        {"id": "HA-C3", "kind": "bar", "label": "Suitable area by scenario (km2)",
         "x_label": "km2", "y_label": "scenario",
         "series": [{"name": "suitable area",
                     "points": [["baseline", b["suitable_km2"]],
                                [f"+{cfg['warming_c']:g} C", a["suitable_km2"]]]}]},
    ]

    # ---- optional sensitivity sweep, off by default
    sens = None
    if payload.get("sensitivity"):
        base = {"seed": cfg["seed"], "warming_c": cfg["warming_c"],
                "precip_change_pct": cfg["precip_change_pct"],
                "suitable_threshold": cfg["suitable_threshold"]}

        def _run(pay):
            return run({**pay, "sensitivity": False})

        def _get(result, key):
            return next((m["value"] for m in result["metrics"] if m["id"] == key),
                        "unknown")

        sens = sweep(
            _run, base,
            params={
                "warming_c": (max(0.0, cfg["warming_c"] - 1.5), cfg["warming_c"] + 1.5),
                "precip_change_pct": (cfg["precip_change_pct"] - 15,
                                      cfg["precip_change_pct"] + 15),
                "suitable_threshold": (max(0.05, cfg["suitable_threshold"] - 0.1),
                                       min(0.95, cfg["suitable_threshold"] + 0.1)),
            },
            outputs={"HA-M2": "Suitable habitat after warming (km2)",
                     "HA-M3": "Change in suitable habitat (km2)",
                     "HA-M9": "Effective K after warming"},
            extract=_get,
        )

    return {
        "eligibility": audit.report(),
        "title": ("Food Chain & Carbon" if payload.get("focus") == "food"
                  else f"Habitat scenario - baseline vs +{cfg['warming_c']:g} C"),
        "headline": headline + " " + food["headline"],
        "metrics": metrics + food["metrics"],
        "tables": (tables + food["tables"]
                   + ([_sens_table(sens, "HA-T8",
                                   "Sensitivity - how far each input moves the answer")]
                      if sens else [])),
        "charts": (charts + ([tornado_chart(sens["ranking"], "HA-C9",
                                            "Which input moves the answer most")]
                             if sens else [])),
        "sensitivity": sens,
        "citations": cites + food["citations"] + audit.citations(),
        "assumptions": [
            "Warming is applied uniformly to every cell; no downscaling, no microclimate.",
            "Suitability is a declared formula, not a fitted species distribution model.",
            "Cells are independent for scoring; dispersal is not simulated, so connectivity is "
            "measured on the grid rather than modelled as movement.",
            "Effective K applies largest-patch share to the lower of food and space limits.",
            *food["assumptions"],
        ],
        "limitations": [
            "This is a prototype for conservation staff. It cannot tell you whether any real "
            "habitat will persist.",
            "Real climate data alone cannot establish field suitability.",
            "Area gains under warming are a property of the thermal curve, not evidence that "
            "warming helps; interrogate the optimum and tolerance before quoting them.",
            "The coupled pipeline bounds effective K to 4–400 for population simulation.",
            *food["limitations"],
        ],
        "gates": [{
            "id": "climate-shock-coupling",
            "state": "met",
            "reason": (f"A +{cfg['warming_c']:g} C shock was applied to every cell, the HSI grid "
                       f"recomputed, and fragmentation, carbon and effective carrying capacity "
                       f"recalculated from the stressed grid."),
            "evidence": (f"suitable area {b['suitable_km2']} -> {a['suitable_km2']} km2 "
                         f"({d_km2:+g}); patches {fb['patches']} -> {fa['patches']}; "
                         f"connectivity {fb['connectivity']} -> {fa['connectivity']}; "
                         f"carbon {eb2['carbon_mt']} -> {ea2['carbon_mt']} Mt C; "
                         f"effective K {k_before} -> {k_after}; thermal stress "
                         f"{thermal_stress}; {unknown_cells} unknown cells excluded throughout"),
        }],
        "handoff": {
            **food["handoff"],
            "k_baseline": k_before,
            "k_warmed": k_after,
            "thermal_stress": thermal_stress,
            "connectivity_baseline": fb["connectivity"],
            "connectivity_warmed": fa["connectivity"],
            "carbon_mt_baseline": eb2["carbon_mt"],
            "carbon_mt_warmed": ea2["carbon_mt"],
            "suitable_km2_warmed": a["suitable_km2"],
        },
    }
