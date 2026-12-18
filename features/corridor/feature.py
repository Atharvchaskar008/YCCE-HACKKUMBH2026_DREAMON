"""
Least-cost wildlife corridor & habitat connectivity planner.

Extends the +2.5 C habitat digital twin by computing minimum-resistance
corridors between disconnected suitable patches using multi-source Dijkstra
search and a Minimum Spanning Tree (MST) over patch pairs.

Honesty rules enforced here:
  * unsurveyed (`None`) cells are hard barriers and are never traversed or
    converted to 0;
  * all resistance exponents and slope weights are declared as assumptions;
  * if fewer than 2 patches exist or an unknown barrier blocks all routes,
    that outcome is reported explicitly rather than fabricated.
"""
import heapq
import json
import math
import time

from features.habitat import feature as habitat

MAX_SIDE = habitat.MAX_SIDE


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


def _parse_custom_grid(raw_json):
    """Parse and validate an uploaded custom landscape JSON payload."""
    try:
        doc = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
    except json.JSONDecodeError as exc:
        raise ValueError(f"custom_grid_json is not valid JSON: {exc}")
    if not isinstance(doc, dict) or "suitability_grid" not in doc:
        raise ValueError("custom_grid_json must be an object containing 'suitability_grid'")

    grid = doc["suitability_grid"]
    if not isinstance(grid, list) or not (4 <= len(grid) <= MAX_SIDE):
        raise ValueError(f"suitability_grid rows must be between 4 and {MAX_SIDE}")
    cols = len(grid[0]) if isinstance(grid[0], list) else 0
    if not (4 <= cols <= MAX_SIDE):
        raise ValueError(f"suitability_grid cols must be between 4 and {MAX_SIDE}")
    if len(grid) * cols > 2000:
        raise ValueError("custom grid exceeds 2000-cell prototype limit")

    clean_grid = []
    for r, row in enumerate(grid):
        if not isinstance(row, list) or len(row) != cols:
            raise ValueError(f"row {r} length does not match cols={cols}")
        crow = []
        for c, val in enumerate(row):
            if val is None or (isinstance(val, str) and val.strip().lower() == "unknown"):
                crow.append(None)
            else:
                try:
                    fv = float(val)
                except (TypeError, ValueError):
                    raise ValueError(f"invalid suitability value at ({r},{c}): {val!r}")
                if not (0.0 <= fv <= 1.0):
                    raise ValueError(f"suitability at ({r},{c}) must be in [0, 1], got {fv}")
                crow.append(round(fv, 4))
        clean_grid.append(crow)

    elev_raw = doc.get("elevation_grid")
    if elev_raw is not None:
        if not isinstance(elev_raw, list) or len(elev_raw) != len(clean_grid):
            raise ValueError("elevation_grid dimensions must match suitability_grid")
        elev_grid = []
        for r, row in enumerate(elev_raw):
            if not isinstance(row, list) or len(row) != cols:
                raise ValueError(f"elevation_grid row {r} length mismatch")
            elev_grid.append([float(x) if x is not None else 0.0 for x in row])
    else:
        elev_grid = [[0.0] * cols for _ in range(len(clean_grid))]

    return {
        "name": str(doc.get("name", "uploaded-landscape")),
        "rows": len(clean_grid),
        "cols": cols,
        "cell_km": float(doc.get("cell_km", 2.0)),
        "suitable_threshold": float(doc.get("suitable_threshold", 0.5)),
        "density_per_km2": float(doc.get("density_per_km2", 0.05)),
        "grid": clean_grid,
        "elev": elev_grid,
    }


def _sky_island_terrain(cfg):
    """
    Deterministic multi-peak sky-island terrain using the same physical fields as
    habitat._terrain, so +2.5 C warming genuinely fragments populations across peaks.
    """
    import random
    rng = random.Random(f"{cfg['seed']}|sky_island")
    rows, cols = cfg["rows"], cfg["cols"]
    cells = []
    for r in range(rows):
        line = []
        for c in range(cols):
            fr, fc = r / max(1, rows - 1), c / max(1, cols - 1)
            peaks = 0.5 + 0.5 * math.cos(fc * math.pi * 2.6) * math.cos(fr * math.pi * 2.2)
            elev = max(0.0, peaks * cfg["max_elev_m"] + rng.uniform(-35, 35))
            wet = cfg["base_precip_mm"] * (0.78 + 0.42 * (1.0 - fr)) \
                + rng.uniform(-50, 50)
            surveyed = rng.random() * 100.0 >= cfg["unsurveyed_pct"]
            line.append({"elev": round(elev, 1), "precip": round(max(0.0, wet), 1),
                         "surveyed": surveyed})
        cells.append(line)
    return cells


def _label_patches(grid, rows, cols, thresh, diagonal=False):
    """Return patches sorted largest-first: list of dicts with cells, area_cells, centroid."""
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        dirs.extend([(1, 1), (1, -1), (-1, 1), (-1, -1)])
    seen = [[False] * cols for _ in range(rows)]
    patches = []
    for r0 in range(rows):
        for c0 in range(cols):
            v = grid[r0][c0]
            if seen[r0][c0] or v is None or v < thresh:
                continue
            stack = [(r0, c0)]
            seen[r0][c0] = True
            cells = []
            while stack:
                r, c = stack.pop()
                cells.append((r, c))
                for dr, dc in dirs:
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < rows and 0 <= cc < cols and not seen[rr][cc]:
                        w = grid[rr][cc]
                        if w is not None and w >= thresh:
                            seen[rr][cc] = True
                            stack.append((rr, cc))
            cells.sort()
            cr = round(sum(r for r, _ in cells) / len(cells), 2)
            cc = round(sum(c for _, c in cells) / len(cells), 2)
            patches.append({
                "cells": cells,
                "cell_set": set(cells),
                "size": len(cells),
                "centroid": (cr, cc),
            })
    patches.sort(key=lambda p: (-p["size"], p["cells"][0]))
    for idx, p in enumerate(patches, 1):
        p["id"] = idx
    return patches


def _cell_resistance(hsi, power):
    """Convert suitability [0, 1] to traversal resistance. Unknown stays None."""
    if hsi is None:
        return None
    return (1.0 / max(hsi, 0.02)) ** power


def _neighbors(r, c, rows, cols, diagonal):
    dirs = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0)]
    if diagonal:
        rt2 = math.sqrt(2.0)
        dirs.extend([(1, 1, rt2), (1, -1, rt2), (-1, 1, rt2), (-1, -1, rt2)])
    for dr, dc, dist in dirs:
        rr, cc = r + dr, c + dc
        if 0 <= rr < rows and 0 <= cc < cols:
            yield rr, cc, dist


def _dijkstra_patch_pair(res_grid, elev_grid, rows, cols, src_cells, dst_set,
                         slope_weight, cell_km, diagonal):
    """
    Multi-source Dijkstra from all cells in src_cells until first cell in dst_set.
    Returns (total_cost, corridor_cells_excluding_endpoints, nodes_expanded) or None.
    Unknown cells (res_grid[r][c] is None) are never entered.
    """
    dist = {}
    parent = {}
    pq = []
    for r, c in src_cells:
        if res_grid[r][c] is None:
            continue
        dist[(r, c)] = 0.0
        parent[(r, c)] = None
        heapq.heappush(pq, (0.0, r, c))

    expanded = 0
    while pq:
        d, r, c = heapq.heappop(pq)
        if d > dist.get((r, c), math.inf):
            continue
        expanded += 1
        if (r, c) in dst_set:
            path = []
            cur = (r, c)
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            path.reverse()
            # Exclude cells already inside src_cells or dst_set to count new corridor land
            src_set = set(src_cells)
            bridge = [pt for pt in path if pt not in src_set and pt not in dst_set]
            return round(d, 4), path, bridge, expanded

        r_u = res_grid[r][c]
        e_u = elev_grid[r][c]
        for rr, cc, step_mult in _neighbors(r, c, rows, cols, diagonal):
            r_v = res_grid[rr][cc]
            if r_v is None:
                continue  # hard barrier: unknown cell never traversed
            slope = abs(elev_grid[rr][cc] - e_u) / max(0.1, 100.0 * cell_km)
            step_cost = step_mult * 0.5 * (r_u + r_v) * (1.0 + slope_weight * slope)
            nd = d + step_cost
            if nd < dist.get((rr, cc), math.inf):
                dist[(rr, cc)] = nd
                parent[(rr, cc)] = (r, c)
                heapq.heappush(pq, (nd, rr, cc))
    return None


def _euclidean_bridge(res_grid, elev_grid, cells_a, cells_b, slope_weight, cell_km, diagonal=False):
    """
    Baseline straight-line (Bresenham) path between closest pair of cells across
    two patches. Respects the same adjacency rule (4-way vs 8-way) as Dijkstra
    and returns 'unknown' if the straight line crosses unsurveyed cells.
    """
    best_pair = None
    best_d2 = math.inf
    for r1, c1 in cells_a:
        for r2, c2 in cells_b:
            d2 = (r1 - r2) ** 2 + (c1 - c2) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_pair = ((r1, c1), (r2, c2))
    (r0, c0), (r1, c1) = best_pair

    pts = []
    dr, dc = abs(r1 - r0), abs(c1 - c0)
    sr = 1 if r1 >= r0 else -1
    sc = 1 if c1 >= c0 else -1
    r, c = r0, c0
    if dc >= dr:
        err = dc / 2.0
        while c != c1:
            pts.append((r, c))
            err -= dr
            if err < 0:
                if not diagonal:
                    pts.append((r, c + sc))
                r += sr
                err += dc
            c += sc
        pts.append((r1, c1))
    else:
        err = dr / 2.0
        while r != r1:
            pts.append((r, c))
            err -= dc
            if err < 0:
                if not diagonal:
                    pts.append((r + sr, c))
                c += sc
                err += dr
            r += sr
        pts.append((r1, c1))

    cost = 0.0
    for i in range(1, len(pts)):
        pr, pc = pts[i - 1]
        cr, cc = pts[i]
        ru, rv = res_grid[pr][pc], res_grid[cr][cc]
        if ru is None or rv is None:
            return "unknown", pts
        step_mult = math.sqrt(2.0) if (pr != cr and pc != cc) else 1.0
        slope = abs(elev_grid[cr][cc] - elev_grid[pr][pc]) / max(0.1, 100.0 * cell_km)
        cost += step_mult * 0.5 * (ru + rv) * (1.0 + slope_weight * slope)
    return round(cost, 4), pts


def _mst_links(patch_count, pair_results):
    """Kruskal MST over candidate patch pairs sorted by least resistance cost."""
    parent = list(range(patch_count))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    chosen = []
    for item in sorted(pair_results, key=lambda x: x["cost"]):
        ra, rb = find(item["i"]), find(item["j"])
        if ra != rb:
            parent[ra] = rb
            chosen.append(item)
    return chosen


def run(payload: dict) -> dict:
    t0 = time.perf_counter()
    seed = int(payload.get("seed", 20260101))
    res_power = _num(payload, "resistance_power", 2.0, 1.0, 4.0)
    slope_weight = _num(payload, "slope_weight", 0.5, 0.0, 5.0)
    max_patches = _num(payload, "max_patches", 4, 2, 8, int)
    min_patch_cells = _num(payload, "min_patch_cells", 3, 1, 100, int)
    corridor_buffer = _num(payload, "corridor_buffer", 0, 0, 1, int)
    diagonal = bool(payload.get("allow_diagonal", False))
    landscape_mode = str(payload.get("landscape_mode", "sky_island"))

    custom_raw = payload.get("custom_grid_json")
    if custom_raw:
        custom = _parse_custom_grid(custom_raw)
        rows, cols = custom["rows"], custom["cols"]
        cell_km = custom["cell_km"]
        thresh = _num(payload, "suitable_threshold", custom["suitable_threshold"], 0.01, 0.99)
        density = custom["density_per_km2"]
        grid = custom["grid"]
        elev_grid = custom["elev"]
        warming_c = _num(payload, "warming_c", 2.5, 0.0, 10.0)
        source_label = f"Uploaded custom grid ({custom['name']})"
    else:
        effective_payload = dict(payload)
        if landscape_mode == "sky_island":
            effective_payload.setdefault("base_temp_c", 26.0)
            effective_payload.setdefault("max_elev_m", 1200.0)
        hab_cfg = habitat._parse(effective_payload)
        hab_cfg["seed"] = seed
        if landscape_mode == "habitat_coupled":
            terrain = habitat._terrain(hab_cfg)
            source_label = f"Coupled habitat warmed grid (+{hab_cfg['warming_c']:g} C, {hab_cfg['rows']}x{hab_cfg['cols']})"
        elif landscape_mode == "sky_island":
            terrain = _sky_island_terrain(hab_cfg)
            source_label = f"Generated sky-island warmed grid (+{hab_cfg['warming_c']:g} C, {hab_cfg['rows']}x{hab_cfg['cols']})"
        else:
            raise ValueError(f"unknown landscape_mode: {landscape_mode!r}")
        rows, cols = hab_cfg["rows"], hab_cfg["cols"]
        cell_km = hab_cfg["cell_km"]
        thresh = hab_cfg["suitable_threshold"]
        density = hab_cfg["density_per_km2"]
        warming_c = hab_cfg["warming_c"]
        precip_scale = 1.0 + hab_cfg["precip_change_pct"] / 100.0
        grid = [
            [habitat._suitability(terrain[r][c], hab_cfg, warming_c, precip_scale)
             for c in range(cols)]
            for r in range(rows)
        ]
        elev_grid = [[terrain[r][c]["elev"] for c in range(cols)] for r in range(rows)]

    cell_area = cell_km ** 2
    unknown_cells = sum(1 for r in range(rows) for c in range(cols) if grid[r][c] is None)
    if unknown_cells == rows * cols:
        raise ValueError("every cell in the landscape is unknown; cannot route corridors")

    patches_all = _label_patches(grid, rows, cols, thresh, diagonal=diagonal)
    viable_patches = [p for p in patches_all if p["size"] >= min_patch_cells][:max_patches]
    if not patches_all:
        raise ValueError(
            f"no suitable habitat cells (>= {thresh}) remain under +{warming_c:g} C; "
            "no patches exist to connect")

    res_grid = [
        [_cell_resistance(grid[r][c], res_power) for c in range(cols)]
        for r in range(rows)
    ]

    # Before-corridor landscape metrics
    total_suit_before = sum(p["size"] for p in patches_all)
    largest_before = patches_all[0]["size"]
    conn_before = round(largest_before / total_suit_before, 4)
    k_before = int(round(total_suit_before * cell_area * conn_before * density))

    pair_results = []
    nodes_expanded = 0
    blocked_pairs = 0
    if len(viable_patches) >= 2:
        for i in range(len(viable_patches)):
            for j in range(i + 1, len(viable_patches)):
                pa, pb = viable_patches[i], viable_patches[j]
                res = _dijkstra_patch_pair(
                    res_grid, elev_grid, rows, cols,
                    pa["cells"], pb["cell_set"], slope_weight, cell_km, diagonal
                )
                if res is None:
                    blocked_pairs += 1
                    continue
                cost, full_path, bridge, exp = res
                nodes_expanded += exp
                euclid_cost, _ = _euclidean_bridge(
                    res_grid, elev_grid, pa["cells"], pb["cells"], slope_weight, cell_km, diagonal=diagonal
                )
                pair_results.append({
                    "i": i, "j": j,
                    "patch_a": pa["id"], "patch_b": pb["id"],
                    "cost": cost, "euclid_cost": euclid_cost,
                    "full_path": full_path, "bridge": bridge,
                })

    mst = _mst_links(len(viable_patches), pair_results) if pair_results else []

    # Collect unique new corridor cells (+ optional 1-cell surveyed buffer)
    spine_cells = set()
    for link in mst:
        spine_cells.update(link["bridge"])

    corridor_cells = set(spine_cells)
    if corridor_buffer > 0 and spine_cells:
        for r, c in list(spine_cells):
            for rr, cc, _ in _neighbors(r, c, rows, cols, False):
                if grid[rr][cc] is not None and grid[rr][cc] < thresh:
                    corridor_cells.add((rr, cc))

    # Build restored suitability grid
    restored_grid = [list(row) for row in grid]
    for r, c in corridor_cells:
        restored_grid[r][c] = max(restored_grid[r][c] or 0.0, round(min(1.0, thresh + 0.25), 4))

    patches_after = _label_patches(restored_grid, rows, cols, thresh, diagonal=diagonal)
    total_suit_after = sum(p["size"] for p in patches_after)
    largest_after = patches_after[0]["size"]
    conn_after = round(largest_after / total_suit_after, 4)
    k_after = int(round(total_suit_after * cell_area * conn_after * density))

    corridor_km2 = round(len(corridor_cells) * cell_area, 2)
    total_cost = round(sum(l["cost"] for l in mst), 2) if mst else 0.0
    delta_k = k_after - k_before
    roi = round((delta_k / corridor_km2) * 10.0, 2) if corridor_km2 > 0 else "unknown"

    # Compare vs Euclidean baseline over the chosen MST pairs
    euclid_known = [l["euclid_cost"] for l in mst if isinstance(l["euclid_cost"], (int, float))]
    dijkstra_for_known = [l["cost"] for l in mst if isinstance(l["euclid_cost"], (int, float))]
    euclid_blocked = sum(1 for l in mst if l["euclid_cost"] == "unknown")
    if euclid_known and sum(euclid_known) > 0:
        savings_pct = round((sum(euclid_known) - sum(dijkstra_for_known)) / sum(euclid_known) * 100.0, 1)
    else:
        savings_pct = "unknown"

    runtime_ms = round((time.perf_counter() - t0) * 1000, 2)

    if len(viable_patches) < 2:
        headline = (
            f"Only {len(viable_patches)} viable patch(es) (>= {min_patch_cells} cells) found under "
            f"+{warming_c:g} C; no inter-patch corridor needed."
        )
    elif not mst:
        headline = (
            f"{len(viable_patches)} viable patches found, but {unknown_cells} unknown barrier cells "
            "blocked every surveyed corridor route."
        )
    else:
        headline = (
            f"Designed {len(mst)} least-cost corridor(s) spanning {len(corridor_cells)} cells "
            f"({corridor_km2} km2): connectivity rose {conn_before} -> {conn_after} and effective K "
            f"recovered {k_before} -> {k_after} (+{delta_k} individuals)."
        )

    cites = [
        {"id": "CO-S1", "kind": "input", "label": "Landscape source",
         "value": source_label,
         "detail": f"threshold {thresh}, unknown cells {unknown_cells} (treated as hard barriers)"},
        {"id": "CO-S2", "kind": "computation", "label": "Multi-source Dijkstra + Kruskal MST",
         "value": f"{nodes_expanded} nodes expanded in {runtime_ms} ms",
         "detail": f"8-way={diagonal}, resistance_power={res_power}, slope_weight={slope_weight}"},
        {"id": "CO-S3", "kind": "computation", "label": "Connectivity & carrying capacity gain",
         "value": f"connectivity {conn_before} -> {conn_after}; K {k_before} -> {k_after}",
         "detail": f"{len(patches_all)} -> {len(patches_after)} patches; {corridor_km2} km2 corridor"},
        {"id": "CO-S4", "kind": "assumption", "label": "Resistance & restoration model",
         "value": f"R = (1/max(HSI,0.02))^{res_power}; slope weight {slope_weight}",
         "detail": "Restoring a corridor cell lifts its local suitability above threshold."},
    ]

    metrics = [
        {"id": "CO-M1", "label": "Viable patches (>= min cells)", "value": len(viable_patches),
         "unit": "patches", "kind": "count",
         "note": f"{len(patches_all)} total patches before restoration", "cites": ["CO-S1"]},
        {"id": "CO-M2", "label": "Corridor links (MST)", "value": len(mst),
         "unit": "links", "kind": "count",
         "note": f"{blocked_pairs} pair(s) blocked by unknown cells", "cites": ["CO-S2"]},
        {"id": "CO-M3", "label": "Protected land required", "value": corridor_km2,
         "unit": "km2", "kind": "count",
         "note": f"{len(corridor_cells)} cells (buffer={corridor_buffer})", "cites": ["CO-S3"]},
        {"id": "CO-M4", "label": "Connectivity (before -> after)",
         "value": f"{conn_before} -> {conn_after}", "kind": "index",
         "note": "largest patch / total suitable", "cites": ["CO-S3"]},
        {"id": "CO-M5", "label": "Effective K (before -> after)",
         "value": f"{k_before} -> {k_after}", "unit": "ind.", "kind": "count",
         "note": f"+{delta_k} capacity restored", "cites": ["CO-S3"]},
        {"id": "CO-M6", "label": "Resistance savings vs straight line",
         "value": savings_pct if savings_pct != "unknown" else "unknown",
         "unit": "%" if savings_pct != "unknown" else "", "kind": "ratio",
         "note": f"{euclid_blocked} straight-line path(s) hit unknown barriers",
         "cites": ["CO-S2"]},
        {"id": "CO-M7", "label": "Conservation ROI", "value": roi,
         "unit": "ind / 10 km2" if roi != "unknown" else "", "kind": "ratio",
         "note": "restored carrying capacity per 10 km2 corridor", "cites": ["CO-S3", "CO-S4"]},
        {"id": "CO-M8", "label": "Dijkstra runtime", "value": runtime_ms,
         "unit": "ms", "kind": "index",
         "note": f"{nodes_expanded} graph states expanded", "cites": ["CO-S2"]},
    ]

    link_rows = []
    for idx, l in enumerate(mst, 1):
        bridge = l["bridge"]
        mean_hsi = (round(sum(grid[r][c] for r, c in bridge) / len(bridge), 3)
                    if bridge else "unknown")
        coords = ", ".join(f"({r},{c})" for r, c in bridge[:6])
        if len(bridge) > 6:
            coords += f" ... (+{len(bridge) - 6})"
        link_rows.append([
            f"L{idx}",
            f"Patch {l['patch_a']} <-> Patch {l['patch_b']}",
            len(bridge),
            round(len(bridge) * cell_area, 2),
            l["cost"],
            l["euclid_cost"],
            mean_hsi,
            coords or "adjacent",
        ])

    waypoint_rows = []
    for r, c in sorted(corridor_cells)[:40]:
        waypoint_rows.append([
            r, c,
            round(elev_grid[r][c], 1),
            grid[r][c] if grid[r][c] is not None else "unknown",
            round(res_grid[r][c], 2) if res_grid[r][c] is not None else "unknown",
            "spine" if (r, c) in spine_cells else "buffer",
        ])

    tables = [
        {"id": "CO-T1", "label": "Minimum-spanning corridor links (Dijkstra vs Euclidean)",
         "columns": ["link", "connects", "cells", "km2", "dijkstra_cost",
                     "euclidean_cost", "mean_hsi", "sample_coords"],
         "rows": link_rows or [["none", "no link computed", 0, 0, "unknown",
                                "unknown", "unknown", "unknown"]],
         "note": "euclidean_cost is 'unknown' when a straight line crosses unsurveyed barrier cells."},
        {"id": "CO-T2", "label": "Corridor waypoint schedule (first 40 cells)",
         "columns": ["row", "col", "elev_m", "warmed_hsi", "resistance", "role"],
         "rows": waypoint_rows or [["unknown", "unknown", "unknown", "unknown", "unknown", "none"]],
         "note": "Actionable grid coordinates for forest department protection."},
    ]

    # Spatial highlight grid: corridor cells boosted to 1.05 so they stand out in dark blue
    highlight_cells = []
    before_cells = []
    for r in range(rows):
        for c in range(cols):
            vb = grid[r][c]
            before_cells.append([r, c, vb])
            if vb is None:
                highlight_cells.append([r, c, None])
            elif (r, c) in corridor_cells:
                highlight_cells.append([r, c, 1.0])
            else:
                highlight_cells.append([r, c, round(vb * 0.75, 4)])

    charts = [
        {"id": "CO-C1", "kind": "grid",
         "label": f"Fragmented landscape (+{warming_c:g} C)",
         "series": [{"name": "warmed", "rows": rows, "cols": cols,
                     "value_label": "warmed HSI", "cells": before_cells}]},
        {"id": "CO-C2", "kind": "grid",
         "label": "Optimal least-cost corridor overlay (1.0 = corridor)",
         "series": [{"name": "corridor", "rows": rows, "cols": cols,
                     "value_label": "corridor / scaled HSI", "cells": highlight_cells}]},
        {"id": "CO-C3", "kind": "bar",
         "label": "Landscape restoration impact (fragmented vs. corridor)",
         "series": [
             {"name": "Fragmented (+dT)", "points": [
                 ["Connectivity (0-1)", conn_before],
                 ["Effective K (ind.)", k_before],
                 ["Patch count", len(patches_all)],
             ]},
             {"name": "With Corridor", "points": [
                 ["Connectivity (0-1)", conn_after],
                 ["Effective K (ind.)", k_after],
                 ["Patch count", len(patches_after)],
             ]},
         ]},
    ]

    if len(viable_patches) < 2:
        conn_gate = {
            "id": "corridor-connectivity-gain", "state": "partial",
            "reason": f"Only {len(viable_patches)} viable patch existed; corridor not needed.",
        }
    elif conn_after > conn_before and mst:
        conn_gate = {
            "id": "corridor-connectivity-gain", "state": "met",
            "reason": "Least-cost MST corridors strictly increased landscape connectivity and K.",
            "evidence": (f"{len(mst)} corridor(s), {corridor_km2} km2; connectivity "
                         f"{conn_before} -> {conn_after}, K {k_before} -> {k_after}"),
        }
    else:
        conn_gate = {
            "id": "corridor-connectivity-gain", "state": "open",
            "reason": "Corridors could not connect patches across unknown barriers.",
        }

    gates = [
        conn_gate,
        {"id": "unknown-barrier-isolation", "state": "met",
         "reason": "Unsurveyed cells were excluded from graph traversal rather than treated as 0.",
         "evidence": f"{unknown_cells} unknown cells marked non-traversable across {rows}x{cols} grid"},
    ]

    return {
        "title": f"Wildlife corridor planner (+{warming_c:g} C connectivity restoration)",
        "headline": headline,
        "metrics": metrics,
        "tables": tables,
        "charts": charts,
        "citations": cites,
        "assumptions": [
            f"Resistance scales inversely with suitability: R = (1/max(HSI,0.02))^{res_power}.",
            f"Elevation slope penalty weight is {slope_weight} per 100m rise per cell.",
            f"Protecting a corridor cell restores its local suitability above {thresh}.",
        ],
        "limitations": [
            "Grid resistance ignores roads, fences, and land-tenure cost unless supplied in custom_grid_json.",
            "Static snapshot under +dT; does not model seasonal migration timing.",
        ],
        "gates": gates,
        "handoff": {
            "k_before": k_before,
            "k_after": k_after,
            "delta_k": delta_k,
            "connectivity_before": conn_before,
            "connectivity_after": conn_after,
            "corridor_cells": len(corridor_cells),
            "corridor_area_km2": corridor_km2,
            "total_resistance_cost": total_cost,
            "corridor_coords": sorted(corridor_cells),
            "runtime_ms": runtime_ms,
        },
    }
