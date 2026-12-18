"""
Find weak links: the single cells holding the habitat network together.

A "weak link" (bridge) is a suitable cell whose loss would split one connected
patch into two or more. Those are the cells a road, a canal or a fire removes
first, so they are where protection buys the most connectivity per hectare.

This module REUSES features/habitat/feature.py for terrain, suitability and
patch finding. It adds no new ecology: the suitability model, the lapse rate,
the thermal response and the patch rule are all the habitat module's, unchanged.

Stdlib only. Deterministic for a given seed. No network call.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.eligibility import landscape_criteria, record_landscape
from features.habitat.feature import (  # noqa: E402
    _parse, _terrain, _suitability, _patches,
)

MAX_REMOVALS = 40


def _grid(cfg, terrain, warming, precip_scale):
    rows, cols = cfg["rows"], cfg["cols"]
    return [[_suitability(terrain[r][c], cfg, warming, precip_scale)
             for c in range(cols)] for r in range(rows)]


def _components(grid, rows, cols, thresh):
    """Label every suitable cell with its component id. Unknown cells are barriers."""
    lab = [[-1] * cols for _ in range(rows)]
    comps = []
    for r0 in range(rows):
        for c0 in range(cols):
            v = grid[r0][c0]
            if lab[r0][c0] != -1 or v is None or v < thresh:
                continue
            cid = len(comps)
            stack, members = [(r0, c0)], []
            lab[r0][c0] = cid
            while stack:
                r, c = stack.pop()
                members.append((r, c))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < rows and 0 <= cc < cols and lab[rr][cc] == -1:
                        w = grid[rr][cc]
                        if w is not None and w >= thresh:
                            lab[rr][cc] = cid
                            stack.append((rr, cc))
            comps.append(members)
    return lab, comps


def _split_sizes(members, drop, thresh, grid):
    """Component sizes inside `members` once `drop` is removed. Local flood fill."""
    live = set(members) - {drop}
    seen = set()
    sizes = []
    for cell in members:
        if cell in seen or cell not in live:
            continue
        stack, n = [cell], 0
        seen.add(cell)
        while stack:
            r, c = stack.pop()
            n += 1
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (r + dr, c + dc)
                if nb in live and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        sizes.append(n)
    return sorted(sizes, reverse=True)


def _bridges(grid, rows, cols, thresh):
    """
    Every suitable cell whose removal raises the patch count of its own component.
    Severity = how many cells end up cut off from the largest remaining fragment.
    """
    _lab, comps = _components(grid, rows, cols, thresh)
    out = []
    for members in comps:
        if len(members) < 3:
            continue
        mset = set(members)
        for cell in members:
            # a cell with fewer than two suitable neighbours cannot be a bridge
            r, c = cell
            deg = sum(1 for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if (r + dr, c + dc) in mset)
            if deg < 2:
                continue
            sizes = _split_sizes(members, cell, thresh, grid)
            if len(sizes) > 1:
                out.append({
                    "cell": [r, c],
                    "hsi": grid[r][c],
                    "fragments": len(sizes),
                    "isolated_cells": sum(sizes[1:]),
                    "patch_cells": len(members),
                })
    out.sort(key=lambda b: (-b["isolated_cells"], -b["fragments"], b["cell"]))
    return out


def _parse_removals(payload, rows, cols):
    raw = payload.get("removed_cells") or []
    if not isinstance(raw, list):
        raise ValueError("removed_cells must be a list of [row, col] pairs")
    if len(raw) > MAX_REMOVALS:
        raise ValueError(
            f"removed_cells holds {len(raw)} cells; this prototype caps removals at "
            f"{MAX_REMOVALS} so the before/after stays readable")
    out = []
    for item in raw:
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            raise ValueError(f"each removed cell must be [row, col], got {item!r}")
        try:
            r, c = int(item[0]), int(item[1])
        except (TypeError, ValueError):
            raise ValueError(f"removed cell {item!r} is not a pair of integers")
        if not (0 <= r < rows and 0 <= c < cols):
            raise ValueError(
                f"removed cell [{r}, {c}] is outside the {rows}x{cols} grid")
        out.append((r, c))
    return out


def run(payload: dict) -> dict:
    audit = landscape_criteria()

    cfg = _parse(payload)
    rows, cols = cfg["rows"], cfg["cols"]
    thresh = cfg["suitable_threshold"]
    cell_area = cfg["cell_km"] ** 2
    terrain = _terrain(cfg)

    removals = _parse_removals(payload, rows, cols)

    grid = _grid(cfg, terrain, 0.0, 1.0)
    unknown_cells = sum(1 for r in range(rows) for c in range(cols) if grid[r][c] is None)
    suitable = sum(1 for r in range(rows) for c in range(cols)
                   if grid[r][c] is not None and grid[r][c] >= thresh)
    if suitable == 0:
        raise ValueError(
            f"no cell reaches the suitability threshold {thresh}; there is no network "
            "to find weak links in. Lower the threshold or raise rainfall.")

    bridges = _bridges(grid, rows, cols, thresh)
    record_landscape(audit, rows * cols, unknown_cells, suitable)
    bset = {tuple(b["cell"]) for b in bridges}

    base_sizes = _patches(grid, rows, cols, thresh)
    base_patches = len(base_sizes)
    base_largest = base_sizes[0] if base_sizes else 0

    # ---- the removal scenario: knock the chosen cells out of the network
    cut = [row[:] for row in grid]
    removed_suitable = []
    removed_ignored = []
    for (r, c) in removals:
        v = grid[r][c]
        if v is None:
            removed_ignored.append([r, c, "unknown"])
        elif v < thresh:
            removed_ignored.append([r, c, "already unsuitable"])
        else:
            removed_suitable.append([r, c])
            cut[r][c] = 0.0  # made unsuitable, NOT unknown: we know it was destroyed

    cut_sizes = _patches(cut, rows, cols, thresh)
    cut_patches = len(cut_sizes)
    cut_largest = cut_sizes[0] if cut_sizes else 0

    d_patches = cut_patches - base_patches
    d_largest_km2 = round((cut_largest - base_largest) * cell_area, 2)
    base_conn = round(base_largest / sum(base_sizes), 4) if base_sizes else "unknown"
    cut_conn = round(cut_largest / sum(cut_sizes), 4) if cut_sizes else "unknown"

    if not removals:
        headline = (
            f"{len(bridges)} of {suitable} suitable cells are weak links: losing any one of "
            f"them alone would break a patch in two. The worst single loss would cut off "
            f"{bridges[0]['isolated_cells'] * cell_area:g} km2."
            if bridges else
            f"No single cell holds this network together: all {base_patches} patches survive "
            "the loss of any one cell. Protection here does not hinge on one place.")
    elif d_patches > 0:
        headline = (
            f"Removing {len(removed_suitable)} cell(s) broke the network into {d_patches} more "
            f"piece(s): {base_patches} patches became {cut_patches}, and the largest connected "
            f"patch shrank by {abs(d_largest_km2):g} km2.")
    elif removed_suitable:
        headline = (
            f"Removing {len(removed_suitable)} cell(s) cost {abs(d_largest_km2):g} km2 of the "
            f"largest patch but did not split it: the patch count stayed at {cut_patches}.")
    else:
        headline = (
            f"None of the {len(removals)} requested cells was suitable habitat, so the network "
            f"is unchanged at {base_patches} patches. Nothing was removed.")

    # ---- severity grid: bridges carry their isolation cost, other cells carry 0
    sev = {tuple(b["cell"]): b["isolated_cells"] for b in bridges}
    weak_cells = []
    habitat_cells = []
    for r in range(rows):
        for c in range(cols):
            v = grid[r][c]
            habitat_cells.append([r, c, v])
            if v is None:
                weak_cells.append([r, c, None])
            elif v < thresh:
                weak_cells.append([r, c, 0])
            else:
                weak_cells.append([r, c, sev.get((r, c), 0)])

    cut_cells = [[r, c, cut[r][c]] for r in range(rows) for c in range(cols)]

    citations = [
        {"id": "WL-S1", "kind": "assumption", "label": "Terrain is GENERATED, not surveyed",
         "value": f"seed {cfg['seed']}",
         "detail": "Elevation and rainfall come from features/habitat's seeded generator. "
                   "They describe no real landscape; this is a simulated example."},
        {"id": "WL-S2", "kind": "computation", "label": "Weak link (bridge) definition",
         "value": "articulation cell, 4-neighbour",
         "detail": "A suitable cell is a weak link when deleting it alone raises the number "
                   "of connected patches in its own component. Found by exhaustive "
                   "single-cell deletion, not by a heuristic."},
        {"id": "WL-S3", "kind": "computation", "label": "Severity",
         "value": "cells cut off from the largest fragment",
         "detail": "After deleting the cell, every fragment except the largest is counted as "
                   "isolated. Reported in cells and in km2 at the stated cell size."},
        {"id": "WL-S4", "kind": "assumption", "label": "Unknown cells are barriers",
         "value": f"{unknown_cells} cells",
         "detail": "Unsurveyed cells never join a patch and never act as a weak link. They "
                   "are unknown, not empty: a corridor may well run through them."},
        {"id": "WL-S5", "kind": "input", "label": "Removal scenario",
         "value": f"{len(removed_suitable)} suitable cell(s) removed",
         "detail": "Removed cells are set to suitability 0, not to unknown, because a "
                   "destroyed cell is a measured loss rather than a gap in survey."},
        {"id": "WL-S6", "kind": "input", "label": "Suitability threshold",
         "value": thresh,
         "detail": "A cell counts as habitat at or above this suitability. The whole network "
                   "is threshold-dependent; change it and the weak links move."},
        {"id": "WL-S7", "kind": "input", "label": "Seed", "value": cfg["seed"],
         "detail": "The same seed reproduces this network exactly."},
    ]

    metrics = [
        {"id": "WL-M1", "label": "Weak links found", "value": len(bridges), "unit": "cells",
         "kind": "count", "note": "single cells whose loss splits a patch",
         "cites": ["WL-S2"]},
        {"id": "WL-M2", "label": "Habitat at risk behind one weak link",
         "value": round((bridges[0]["isolated_cells"] * cell_area) if bridges else 0, 2),
         "unit": "km2", "kind": "count", "note": "worst single cell",
         "cites": ["WL-S3"]},
        {"id": "WL-M3", "label": "Patches now", "value": base_patches, "unit": "patches",
         "kind": "count", "cites": ["WL-S2"]},
        {"id": "WL-M4", "label": "Patches after removal", "value": cut_patches,
         "unit": "patches", "kind": "count", "cites": ["WL-S5"]},
        {"id": "WL-M5", "label": "Change in patch count", "value": d_patches,
         "unit": "patches", "kind": "count",
         "note": "positive means the network broke apart", "cites": ["WL-S5"]},
        {"id": "WL-M6", "label": "Largest connected patch now",
         "value": round(base_largest * cell_area, 2), "unit": "km2", "kind": "count",
         "cites": ["WL-S2"]},
        {"id": "WL-M7", "label": "Largest connected patch after removal",
         "value": round(cut_largest * cell_area, 2), "unit": "km2", "kind": "count",
         "cites": ["WL-S5"]},
        {"id": "WL-M8", "label": "Connectivity now", "value": base_conn, "unit": "0-1",
         "kind": "index", "note": "share of habitat inside the largest patch",
         "cites": ["WL-S2"]},
        {"id": "WL-M9", "label": "Connectivity after removal", "value": cut_conn,
         "unit": "0-1", "kind": "index", "cites": ["WL-S5"]},
        {"id": "WL-M10", "label": "Cells never surveyed", "value": unknown_cells,
         "unit": "cells", "kind": "count", "note": "unknown, not lost",
         "cites": ["WL-S4"]},
    ]

    tables = [
        {"id": "WL-T1", "label": "Weakest links, worst first",
         "columns": ["rank", "row", "col", "suitability", "habitat cut off (km2)",
                     "fragments made", "source"],
         "rows": [[i, b["cell"][0], b["cell"][1], b["hsi"],
                   round(b["isolated_cells"] * cell_area, 2), b["fragments"], "WL-S3"]
                  for i, b in enumerate(bridges[:12], 1)] or
                 [["unknown"] * 7],
         "note": ("Protecting a cell high on this list buys more connectivity per hectare "
                  "than protecting an average cell. Ranking is by habitat cut off.")},
        {"id": "WL-T2", "label": "Removal scenario",
         "columns": ["row", "col", "status"],
         "rows": ([[r, c, "removed - was suitable habitat"] for r, c in removed_suitable]
                  + [[r, c, f"ignored - {why}"] for r, c, why in removed_ignored]
                  or [["unknown", "unknown", "nothing removed in this run"]]),
         "note": "Restore by running again with an empty removal list; the seed is unchanged, "
                 "so the original network returns exactly."},
    ]

    charts = [
        {"id": "WL-C1", "kind": "grid", "label": "Habitat suitability today",
         "series": [{"rows": rows, "cols": cols, "cells": habitat_cells,
                     "value_label": "suitability", "domain": [0, 1]}]},
        {"id": "WL-C2", "kind": "grid",
         "label": "Weak links - darker means more habitat cut off if this one cell is lost",
         "series": [{"rows": rows, "cols": cols, "cells": weak_cells,
                     "value_label": "cells cut off"}]},
        {"id": "WL-C3", "kind": "grid",
         "label": f"Habitat after removing {len(removed_suitable)} cell(s)",
         "series": [{"rows": rows, "cols": cols, "cells": cut_cells,
                     "value_label": "suitability", "domain": [0, 1]}]},
        {"id": "WL-C4", "kind": "bar", "label": "Patch count",
         "series": [{"label": "patches",
                     "points": [{"x": "now", "y": base_patches},
                                {"x": "after removal", "y": cut_patches}]}]},
    ]

    return {
        "eligibility": audit.report(),
        "title": "Find weak links",
        "headline": headline,
        "metrics": metrics,
        "tables": tables,
        "charts": charts,
        "citations": citations + audit.citations(),
        "assumptions": [
            "The landscape is generated from the seed, not surveyed. Treat every map here as "
            "a worked example of the method, not as a map of anywhere.",
            "Movement is 4-neighbour and binary: a cell is passable or it is not. Real animals "
            "cross partially suitable ground, so this understates connectivity.",
            "Unsurveyed cells are treated as barriers. If they turn out to be habitat, some "
            "weak links on this list are not weak at all.",
        ],
        "limitations": [
            "Only single-cell losses are tested. Two cells lost together can split a network "
            "that neither splits alone, and that case is not searched here.",
            "No species is named and no dispersal distance is fitted, so severity is in "
            "habitat cut off, not in population lost.",
            "Removed cells are set to zero suitability instantly. Real habitat loss is "
            "gradual and partial.",
        ],
        "gates": [],
    }
