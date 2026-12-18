"""
Reconnect habitats: the cheapest ground to restore so two patches become one.

Given the habitat network, this finds least-cost routes between the largest
separated patches and reports what each route would cost to restore and what
it would buy in connectivity. A route is only offered as COMPATIBLE when every
cell on it already scores at or above a stated suitability floor, so the
restoration is plausible rather than wishful.

This module REUSES features/habitat/feature.py for terrain, suitability and
patch finding. It adds no new ecology.

Stdlib only. Deterministic for a given seed. No network call.
"""
import heapq
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.eligibility import landscape_criteria, record_landscape
from features.habitat.feature import (  # noqa: E402
    _num, _parse, _terrain, _suitability, _patches,
)
from features.weaklinks.feature import _components  # noqa: E402

NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _route(grid, lab, rows, cols, src_id, targets, thresh, floor):
    """
    Least-cost route from component src_id to any component in `targets`.

    Cost of stepping onto a cell = (1 - suitability): restoring nearly suitable
    ground is cheap, restoring hostile ground is dear. Cells already inside a
    patch cost nothing. Unknown cells are not routable - we will not plan a
    corridor through ground nobody has surveyed.
    """
    dist = {}
    prev = {}
    pq = []
    for r in range(rows):
        for c in range(cols):
            if lab[r][c] == src_id:
                dist[(r, c)] = 0.0
                heapq.heappush(pq, (0.0, r, c))
    while pq:
        d, r, c = heapq.heappop(pq)
        if d > dist.get((r, c), float("inf")):
            continue
        if lab[r][c] in targets:
            # walk the chain back to the source patch
            path = [(r, c)]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            path.reverse()
            return d, path, lab[r][c]
        for dr, dc in NEIGHBOURS:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < rows and 0 <= cc < cols):
                continue
            v = grid[rr][cc]
            if v is None:
                continue  # never route through unsurveyed ground
            if v < thresh and v < floor:
                continue  # below the compatibility floor: not restorable here
            step = 0.0 if v >= thresh else (1.0 - v)
            nd = d + step
            if nd < dist.get((rr, cc), float("inf")):
                dist[(rr, cc)] = nd
                prev[(rr, cc)] = (r, c)
                heapq.heappush(pq, (nd, rr, cc))
    return None, None, None


def run(payload: dict) -> dict:
    audit = landscape_criteria()
    audit.exclude("CO-floor", "Omit scored cells below the corridor floor from routing.",
                  "These cells fall outside the assumed restoration range.", "cells")

    cfg = _parse(payload)
    rows, cols = cfg["rows"], cfg["cols"]
    thresh = cfg["suitable_threshold"]
    cell_area = cfg["cell_km"] ** 2
    floor = _num(payload, "corridor_min_hsi", 0.25, 0.0, 0.99)
    max_links = _num(payload, "max_corridors", 3, 1, 12, int)
    if floor >= thresh:
        raise ValueError(
            f"corridor_min_hsi ({floor}) must be below the suitability threshold "
            f"({thresh}); otherwise every routable cell is already habitat and there is "
            "nothing to restore")

    terrain = _terrain(cfg)
    grid = [[_suitability(terrain[r][c], cfg, 0.0, 1.0) for c in range(cols)]
            for r in range(rows)]
    unknown_cells = sum(1 for r in range(rows) for c in range(cols) if grid[r][c] is None)

    lab, comps = _components(grid, rows, cols, thresh)
    record_landscape(audit, rows * cols, unknown_cells, sum(map(len, comps)))
    audit.record("CO-floor", removed=sum(1 for row in grid for v in row if v is not None and v < floor))
    sizes = sorted(((len(m), i) for i, m in enumerate(comps)), reverse=True)
    if not sizes:
        raise ValueError(
            f"no cell reaches the suitability threshold {thresh}; there are no patches "
            "to reconnect.")
    if len(sizes) == 1:
        raise ValueError(
            f"the habitat is already one connected patch of {sizes[0][0]} cells; there is "
            "nothing to reconnect. Raise the suitability threshold to split it, or use "
            "Find weak links to see what holds it together.")

    total_cells = sum(z for z, _ in sizes)
    hub = sizes[0][1]
    joined = {hub}
    corridors = []
    rejected = []

    # grow outward from the largest patch, cheapest reachable patch first
    for _ in range(max_links):
        best = None
        for z, cid in sizes:
            if cid in joined:
                continue
            cost, path, hit = _route(grid, lab, rows, cols, cid, joined, thresh, floor)
            if path is None:
                rejected.append({"patch": cid, "cells": z,
                                 "why": "no route above the compatibility floor"})
                continue
            # the restorable middle: cells on the path not already habitat
            restore = [(r, c) for (r, c) in path
                       if grid[r][c] is not None and grid[r][c] < thresh]
            if best is None or len(restore) < len(best["restore"]):
                best = {"patch": cid, "cells": z, "cost": cost, "path": path,
                        "restore": restore, "to": hit}
        if best is None:
            break
        joined.add(best["patch"])
        corridors.append(best)

    # every corridor offered is compatible by construction; state the weakest cell
    rebuilt = [row[:] for row in grid]
    restore_cells = []
    for k in corridors:
        for (r, c) in k["restore"]:
            if (r, c) not in restore_cells:
                restore_cells.append((r, c))
    for (r, c) in restore_cells:
        rebuilt[r][c] = thresh  # restored to exactly the threshold, nothing more

    before_sizes = _patches(grid, rows, cols, thresh)
    after_sizes = _patches(rebuilt, rows, cols, thresh)
    b_largest = before_sizes[0] if before_sizes else 0
    a_largest = after_sizes[0] if after_sizes else 0
    b_conn = round(b_largest / sum(before_sizes), 4) if before_sizes else "unknown"
    a_conn = round(a_largest / sum(after_sizes), 4) if after_sizes else "unknown"
    restore_km2 = round(len(restore_cells) * cell_area, 2)
    gain_km2 = round((a_largest - b_largest) * cell_area, 2)
    ratio = round(gain_km2 / restore_km2, 2) if restore_km2 else "unknown"

    if not corridors:
        headline = (
            f"No compatible corridor was found. All {len(sizes)} patches are separated by "
            f"ground scoring below the {floor:g} compatibility floor, or by unsurveyed cells "
            "this tool will not plan through.")
    else:
        headline = (
            f"Restoring {restore_km2:g} km2 along {len(corridors)} compatible corridor(s) would "
            f"join {len(corridors) + 1} patches into one and grow the largest connected "
            f"habitat by {gain_km2:g} km2 - {ratio} km2 connected for every km2 restored.")

    cite_floor = (f"{floor:g} suitability; every corridor cell scores at or above it")
    citations = [
        {"id": "CO-S1", "kind": "assumption", "label": "Terrain is GENERATED, not surveyed",
         "value": f"seed {cfg['seed']}",
         "detail": "Elevation and rainfall come from features/habitat's seeded generator. "
                   "This is a simulated example, not a map of any real place."},
        {"id": "CO-S2", "kind": "computation", "label": "Route search",
         "value": "Dijkstra, 4-neighbour, cost = 1 - suitability",
         "detail": "Cells already inside a patch cost nothing to cross; restoring a cell "
                   "costs in proportion to how far below the threshold it sits. The route "
                   "returned is a true least-cost path, not a straight line."},
        {"id": "CO-S3", "kind": "assumption", "label": "Compatibility floor",
         "value": cite_floor,
         "detail": "A corridor is only offered when every cell on it is already this close "
                   "to habitat. Ground below the floor is treated as not restorable, so the "
                   "tool does not propose planting a corridor across hostile terrain."},
        {"id": "CO-S4", "kind": "assumption", "label": "Unknown cells are not routable",
         "value": f"{unknown_cells} cells",
         "detail": "No corridor is planned through unsurveyed ground. A corridor may well "
                   "exist there; it cannot be claimed from a survey that was never done."},
        {"id": "CO-S5", "kind": "computation", "label": "Restoration outcome",
         "value": f"restored cells set to exactly {thresh}",
         "detail": "A restored cell is given the minimum suitability that counts as habitat "
                   "and no more. The connectivity gain is therefore a floor, not a best case."},
        {"id": "CO-S6", "kind": "computation", "label": "Connectivity",
         "value": "share of habitat inside the largest patch",
         "detail": "Same definition as the habitat module's connectivity index, so the two "
                   "views can be compared directly."},
        {"id": "CO-S7", "kind": "input", "label": "Seed", "value": cfg["seed"],
         "detail": "The same seed reproduces this network and these routes exactly."},
    ]

    metrics = [
        {"id": "CO-M1", "label": "Compatible corridors found", "value": len(corridors),
         "unit": "corridors", "kind": "count", "cites": ["CO-S3"]},
        {"id": "CO-M2", "label": "Land to restore", "value": restore_km2, "unit": "km2",
         "kind": "count", "note": "cells below threshold along the routes",
         "cites": ["CO-S2"]},
        {"id": "CO-M3", "label": "Connected habitat gained", "value": gain_km2, "unit": "km2",
         "kind": "count", "cites": ["CO-S5"]},
        {"id": "CO-M4", "label": "Connected km2 per km2 restored", "value": ratio,
         "unit": "ratio", "kind": "index", "note": "higher is better value for money",
         "cites": ["CO-S5"]},
        {"id": "CO-M5", "label": "Separate patches now", "value": len(before_sizes),
         "unit": "patches", "kind": "count", "cites": ["CO-S6"]},
        {"id": "CO-M6", "label": "Separate patches after restoration",
         "value": len(after_sizes), "unit": "patches", "kind": "count", "cites": ["CO-S5"]},
        {"id": "CO-M7", "label": "Largest patch now", "value": round(b_largest * cell_area, 2),
         "unit": "km2", "kind": "count", "cites": ["CO-S6"]},
        {"id": "CO-M8", "label": "Largest patch after restoration",
         "value": round(a_largest * cell_area, 2), "unit": "km2", "kind": "count",
         "cites": ["CO-S5"]},
        {"id": "CO-M9", "label": "Connectivity now", "value": b_conn, "unit": "0-1",
         "kind": "index", "cites": ["CO-S6"]},
        {"id": "CO-M10", "label": "Connectivity after restoration", "value": a_conn,
         "unit": "0-1", "kind": "index", "cites": ["CO-S5", "CO-S6"]},
        {"id": "CO-M11", "label": "Cells never surveyed", "value": unknown_cells,
         "unit": "cells", "kind": "count", "note": "unknown, not lost; never routed through",
         "cites": ["CO-S4"]},
    ]

    corridor_rows = []
    for i, k in enumerate(corridors, 1):
        weakest = min((grid[r][c] for (r, c) in k["restore"]), default="unknown")
        corridor_rows.append([
            i, k["cells"], len(k["path"]),
            round(len(k["path"]) * cfg["cell_km"], 2),
            len(k["restore"]), round(len(k["restore"]) * cell_area, 2),
            weakest, "compatible", "CO-S3",
        ])

    tables = [
        {"id": "CO-T1", "label": "Compatible corridors, cheapest first",
         "columns": ["corridor", "patch cells joined", "route cells", "route length (km)",
                     "cells to restore", "land to restore (km2)", "weakest cell on route",
                     "status", "source"],
         "rows": corridor_rows or [["unknown"] * 9],
         "note": ("Every row is a route on which no cell scores below the compatibility "
                  "floor. Routes that failed that test are listed separately and are not "
                  "offered as options.")},
        {"id": "CO-T2", "label": "Patches this tool could not reach",
         "columns": ["patch cells", "reason"],
         "rows": ([[r["cells"], r["why"]] for r in rejected]
                  or [["unknown", "every patch considered was reachable"]]),
         "note": "A patch is unreachable when the only ground between it and the network "
                 "falls below the compatibility floor, or is unsurveyed."},
        {"id": "CO-T3", "label": "Connectivity before and after restoration",
         "columns": ["state", "patches", "largest patch (km2)", "connectivity", "source"],
         "rows": [
             ["now", len(before_sizes), round(b_largest * cell_area, 2), b_conn, "CO-S6"],
             ["after restoration", len(after_sizes), round(a_largest * cell_area, 2),
              a_conn, "CO-S5"],
         ]},
    ]

    plan_cells = []
    restore_set = set(restore_cells)
    path_set = {cell for k in corridors for cell in k["path"]}
    for r in range(rows):
        for c in range(cols):
            v = grid[r][c]
            if v is None:
                plan_cells.append([r, c, None])
            elif (r, c) in restore_set:
                plan_cells.append([r, c, 1.0])      # restore this
            elif (r, c) in path_set:
                plan_cells.append([r, c, 0.6])      # route runs through existing habitat
            elif v >= thresh:
                plan_cells.append([r, c, 0.3])      # habitat, off-route
            else:
                plan_cells.append([r, c, 0.0])

    charts = [
        {"id": "CO-C1", "kind": "grid", "label": "Habitat today, before any restoration",
         "series": [{"rows": rows, "cols": cols,
                     "cells": [[r, c, grid[r][c]] for r in range(rows) for c in range(cols)],
                     "value_label": "suitability", "domain": [0, 1]}]},
        {"id": "CO-C2", "kind": "grid", "label": "Habitat after restoring the corridors",
         "series": [{"rows": rows, "cols": cols,
                     "cells": [[r, c, rebuilt[r][c]] for r in range(rows) for c in range(cols)],
                     "value_label": "suitability", "domain": [0, 1]}]},
        {"id": "CO-C3", "kind": "grid",
         "label": "The plan - darkest cells are the land to restore",
         "series": [{"rows": rows, "cols": cols, "cells": plan_cells,
                     "value_label": "plan", "domain": [0, 1]}]},
        {"id": "CO-C4", "kind": "bar", "label": "Largest connected habitat (km2)",
         "series": [{"label": "km2",
                     "points": [{"x": "now", "y": round(b_largest * cell_area, 2)},
                                {"x": "after restoration",
                                 "y": round(a_largest * cell_area, 2)}]}]},
    ]

    return {
        "eligibility": audit.report(),
        "title": "Reconnect habitats",
        "headline": headline,
        "metrics": metrics,
        "tables": tables,
        "charts": charts,
        "citations": citations + audit.citations(),
        "assumptions": [
            "The landscape is generated from the seed, not surveyed. Every route here is a "
            "worked example of the method, not a proposal for any real place.",
            "Movement and restoration are both 4-neighbour and one cell wide. A real corridor "
            "needs width, and width is not costed here.",
            "A restored cell is assumed to reach exactly the suitability threshold. Restoration "
            "ecology rarely delivers that cleanly or that fast.",
        ],
        "limitations": [
            "Corridors are grown greedily outward from the largest patch. That is not proven "
            "to be the cheapest possible set of corridors overall.",
            "No species, dispersal distance or home range is used, so a corridor that is "
            "connected on this grid may still be unusable by the animal in question.",
            "Cost is suitability distance only. Land price, ownership, roads and human use "
            "are not represented at all, and they usually decide what is actually possible.",
        ],
        "gates": [],
    }
