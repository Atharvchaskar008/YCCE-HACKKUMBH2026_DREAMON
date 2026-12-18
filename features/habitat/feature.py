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
  * the link to population is expressed as a carrying-capacity suggestion the
    user must carry over by hand, not an automatic claim.
"""
import math
import random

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
    cfg = {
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
        "density_per_km2": _num(payload, "density_per_km2", 0.35, 0.0001, 100.0),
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
    return (cfg["base_temp_c"]
            - (cell["elev"] / 100.0) * cfg["lapse_c_per_100m"]
            + warming)


def _suitability(cell, cfg, warming, precip_scale):
    """0..1 suitability, or None when the cell was never surveyed."""
    if not cell["surveyed"]:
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


def run(payload: dict) -> dict:
    cfg = _parse(payload)
    terrain = _terrain(cfg)
    rows, cols = cfg["rows"], cfg["cols"]
    cell_area = cfg["cell_km"] ** 2
    thresh = cfg["suitable_threshold"]

    before, after = [], []
    for r in range(rows):
        before.append([_suitability(terrain[r][c], cfg, 0.0, 1.0) for c in range(cols)])
        after.append([_suitability(terrain[r][c], cfg, cfg["warming_c"],
                                   1.0 + cfg["precip_change_pct"] / 100.0)
                      for c in range(cols)])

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

    k_before = int(round(b["suitable_km2"] * cfg["density_per_km2"]))
    k_after = int(round(a["suitable_km2"] * cfg["density_per_km2"]))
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
        headline = (f"A +{cfg['warming_c']:g} C stress INCREASED scored suitable habitat by "
                    f"{d_km2:g} km2 ({pct:+.1f}%) - cooler high-elevation cells moved toward the "
                    f"thermal optimum. This is a model artefact to interrogate, not good news.")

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
         "detail": "A user-supplied planning figure. This is how habitat area is turned into a "
                   "suggested carrying capacity K for the population module."},
        {"id": "HA-S10", "kind": "input", "label": "Seed",
         "value": str(cfg["seed"]),
         "detail": "Terrain generation and unsurveyed-cell placement derive from this seed only."},
    ]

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
        {"id": "HA-M8", "label": "Suggested K for population module",
         "value": f"{k_after} (was {k_before})", "kind": "count",
         "note": "carry this into the population module's managed/baseline K by hand",
         "cites": ["HA-S9"]},
    ]

    tables = [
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
                     "value_label": "suitability",
                     "cells": [[r, c, before[r][c]] for r in range(rows) for c in range(cols)]}]},
        {"id": "HA-C2", "kind": "grid",
         "label": f"Habitat suitability under +{cfg['warming_c']:g} C",
         "series": [{"name": "stressed", "rows": rows, "cols": cols,
                     "value_label": "suitability",
                     "cells": [[r, c, after[r][c]] for r in range(rows) for c in range(cols)]}]},
        {"id": "HA-C3", "kind": "bar", "label": "Suitable area by scenario (km2)",
         "x_label": "km2", "y_label": "scenario",
         "series": [{"name": "suitable area",
                     "points": [["baseline", b["suitable_km2"]],
                                [f"+{cfg['warming_c']:g} C", a["suitable_km2"]]]}]},
    ]

    return {
        "title": f"Habitat scenario - baseline vs +{cfg['warming_c']:g} C",
        "headline": headline,
        "metrics": metrics,
        "tables": tables,
        "charts": charts,
        "citations": cites,
        "assumptions": [
            "TERRAIN IS SYNTHETIC. Elevation and precipitation are produced by a seeded "
            "generator so the tool can be demonstrated without a data download. No real "
            "landscape is represented.",
            "Warming is applied uniformly to every cell; no downscaling, no microclimate.",
            "Suitability is a declared formula, not a fitted species distribution model.",
            "Unsurveyed cells are chosen at random by seed, not by any real survey gap.",
            "Cells are independent: no dispersal, connectivity, patch size or edge effect.",
            "Carrying capacity is suggested by multiplying area by a user-supplied density.",
        ],
        "limitations": [
            "This is a prototype for conservation staff. It cannot tell you whether any real "
            "habitat will persist.",
            "Replacing the generator with real raster data is required before any field use; "
            "the scoring code would be reused unchanged, the inputs would not.",
            "Area gains under warming are a property of the thermal curve, not evidence that "
            "warming helps; interrogate the optimum and tolerance before quoting them.",
            "No ecological claim is made about any named species.",
            "Habitat constrains the population module only through the suggested K, which a "
            "human must transfer deliberately. No automatic coupling is implied.",
        ],
        "gates": [
            {"id": "molecular-comparison", "state": "open",
             "reason": "Spatial module. Reads no sequences and performs no comparison."},
            {"id": "crispr-design-specificity", "state": "open",
             "reason": "No genomic intervention is modelled or recommended."},
        ],
    }
