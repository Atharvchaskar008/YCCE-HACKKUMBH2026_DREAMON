"""Structural connectivity under DREAMON's four-neighbour habitat model."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

from features.habitat import feature as habitat

DEMOS = Path(__file__).resolve().parents[2] / "data/critical_habitat/synthetic.json"
MAX_CELLS = 40_000


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high


def _source(payload, threshold):
    if sum(key in payload for key in ("grid", "demo", "habitat")) > 1:
        raise ValueError("Choose only one of grid, demo or habitat.")
    if "grid" in payload:
        return payload["grid"], "User HSI grid"
    if "habitat" in payload:
        scenario = payload["habitat"]
        if scenario not in ("baseline", "stressed"):
            raise ValueError("Choose baseline or stressed habitat.")
        # Use the public habitat result, including its rounded HSI values.
        result = habitat.run({"seed": payload.get("seed", 20260101),
                              "suitable_threshold": threshold})
        series = next(c["series"][0] for c in result["charts"]
                      if c["kind"] == "grid" and c["series"][0]["name"] == scenario)
        grid = [[None] * series["cols"] for _ in range(series["rows"])]
        for r, c, value in series["cells"]:
            grid[r][c] = value
        return grid, f"Synthetic DREAMON habitat · {scenario}"
    demo = payload.get("demo", "bridge")
    demos = json.loads(DEMOS.read_text(encoding="utf-8"))
    if not isinstance(demo, str) or demo not in demos:
        raise ValueError("Unknown synthetic demo.")
    return demos[demo], f"Synthetic demo · {demo}"


def _validate(grid, payload):
    if not isinstance(grid, list) or not grid or not isinstance(grid[0], list) or not grid[0]:
        raise ValueError("Enter a nonempty rectangular grid.")
    rows, cols = len(grid), len(grid[0])
    if rows * cols > MAX_CELLS:
        raise ValueError(f"At most {MAX_CELLS} cells are supported.")
    for line in grid:
        if not isinstance(line, list) or len(line) != cols:
            raise ValueError("All grid rows must have the same length.")
        if any(x is not None and not _number(x, 0, 1) for x in line):
            raise ValueError("Use numbers from 0 to 1 or null for unsurveyed cells.")
    if "bounds" in payload:
        b = payload["bounds"]
        if ("grid" not in payload or not isinstance(b, list) or len(b) != 4
                or not all(_number(v, -180, 180) for v in b)
                or not (b[0] < b[2] and -90 <= b[1] < b[3] <= 90)):
            raise ValueError("Supply [west, south, east, north] WGS84 bounds for a custom grid.")
    removed = payload.get("removed", [])
    if not isinstance(removed, list) or len(removed) > rows * cols:
        raise ValueError("Provide a list of removed [row, column] cells.")
    blocked = set()
    for cell in removed:
        if (not isinstance(cell, list) or len(cell) != 2
                or any(type(i) is not int for i in cell)
                or not (0 <= cell[0] < rows and 0 <= cell[1] < cols)):
            raise ValueError("Each removal must be an in-range zero-based [row, column].")
        blocked.add(tuple(cell))
    return blocked


def _graph(grid, threshold):
    graph = {}
    for r, line in enumerate(grid):
        for c, value in enumerate(line):
            if value is None or value < threshold:
                continue
            node = (r, c)
            graph[node] = []
            for previous in ((r - 1, c), (r, c - 1)):
                if previous in graph:
                    graph[node].append(previous)
                    graph[previous].append(node)
    return graph


def _tarjan(graph, blocked=frozenset()):
    """Return component labels, sizes and the pieces created by each cut vertex."""
    discovery, low, subtree, labels, sizes = {}, {}, {}, {}, {}
    separated = defaultdict(list)
    for root in graph:
        if root in discovery or root in blocked:
            continue
        region = len(sizes) + 1
        discovery[root] = low[root] = len(discovery)
        labels[root], subtree[root] = region, 1
        # Each iterator remembers where to resume after a child finishes.
        stack = [(root, None, iter(graph[root]))]
        while stack:
            u, parent, neighbours = stack[-1]
            v = next(neighbours, None)
            if v is None:
                stack.pop()
                if parent is not None:
                    subtree[parent] += subtree[u]
                    low[parent] = min(low[parent], low[u])
                    if low[u] >= discovery[parent]:
                        separated[parent].append(subtree[u])
            elif v != parent and v not in blocked:
                if v in discovery:
                    low[u] = min(low[u], discovery[v])
                else:
                    discovery[v] = low[v] = len(discovery)
                    labels[v], subtree[v] = region, 1
                    stack.append((v, u, iter(graph[v])))
        sizes[region] = subtree[root]

    cuts = {}
    for u, parts in separated.items():
        # The remainder contains the parent. A root has no remainder, so
        # it qualifies only with two or more independent DFS children.
        remainder = sizes[labels[u]] - 1 - sum(parts)
        if remainder:
            parts.append(remainder)
        if len(parts) > 1:
            cuts[u] = sorted(parts, reverse=True)
    return labels, sizes, cuts


def _pairs(parts):
    """Unordered pairs of surviving cells placed in different pieces."""
    return (sum(parts) ** 2 - sum(n * n for n in parts)) // 2


def _ranking(cuts):
    ranked = sorted(cuts, key=lambda u: (-_pairs(cuts[u]), u))
    rows = []
    for r, c in ranked:
        parts = cuts[r, c]
        score = _pairs(parts)
        rank = rows[-1][0] if rows and rows[-1][-1] == score else len(rows) + 1
        rows.append([rank, r + 1, c + 1, len(parts), " + ".join(map(str, parts)), score])
    return rows


def _loss(before, after):
    return round(100 * (before - after) / before, 4) if before else "unknown"


def run(payload: dict) -> dict:
    if not isinstance(payload, dict) or type(payload.get("seed", 0)) is not int:
        raise ValueError("Expected an object with an optional integer seed.")
    if payload.keys() - {"seed", "grid", "demo", "habitat", "suitable_threshold", "bounds", "removed"}:
        raise ValueError("Unexpected parameter. See the Critical Habitat Detector input guide.")
    threshold = payload.get("suitable_threshold", 0.5)
    if not _number(threshold, 0.01, 0.99):
        raise ValueError("Suitability threshold must be between 0.01 and 0.99.")
    grid, source = _source(payload, threshold)
    blocked = _validate(grid, payload)
    graph = _graph(grid, threshold)
    if not blocked.issubset(graph):
        raise ValueError("Only known suitable cells can be removed.")

    baseline = _tarjan(graph) if blocked else None
    start = perf_counter()
    labels, sizes, cuts = _tarjan(graph, blocked)
    elapsed = round((perf_counter() - start) * 1000, 6)
    original, old_sizes, old_cuts = baseline or (labels, sizes, cuts)

    # A surviving region has exactly one ancestor because the simulation
    # only deletes nodes. Count splits even if another region disappears.
    ancestors = {region: original[node] for node, region in labels.items()}
    children = Counter(ancestors.values())
    extra = sum(n - 1 for n in children.values())
    largest = max(sizes.values(), default=0)
    previous = max(old_sizes.values(), default=0)
    rows, cols = len(grid), len(grid[0])
    unknown = sum(x is None for line in grid for x in line)
    comparisons = [
        ("Suitable habitat", len(original), len(labels), "cells"),
        ("Critical locations", len(old_cuts), len(cuts), "cells"),
        ("Connected regions", len(old_sizes), len(sizes), "regions"),
        ("Largest region", previous, largest, "cells"),
    ]
    metrics = [
        {"id": f"CH-M{i}", "label": label, "value": after, "unit": unit, "kind": "count",
         "note": f"Original {before}", "cites": ["CH-S1", "CH-S2"]}
        for i, (label, before, after, unit) in enumerate(comparisons, 1)
    ]
    metrics.extend([
        {"id": "CH-M5", "label": "Habitat area lost", "value": _loss(len(original), len(labels)),
         "unit": "%", "kind": "ratio", "cites": ["CH-S1", "CH-S3"]},
        {"id": "CH-M6", "label": "Largest region lost", "value": _loss(previous, largest),
         "unit": "%", "kind": "ratio", "cites": ["CH-S2", "CH-S3"]},
        {"id": "CH-M7", "label": "Newly disconnected regions", "value": extra,
         "unit": "regions", "kind": "count", "cites": ["CH-S3"]},
        {"id": "CH-M8", "label": "Tarjan runtime", "value": elapsed, "unit": "ms",
         "kind": "index", "volatile": True, "cites": ["CH-S4"]},
    ])

    def chart(cid, label, values):
        return {"id": cid, "label": label, "kind": "grid",
                "series": [{"name": label, "value_label": label, "rows": rows, "cols": cols,
                            "cells": [[r, c, None if x is None else values(r, c)]
                                      for r, line in enumerate(grid) for c, x in enumerate(line)]}]}

    tables = [
        {"id": "CH-T1", "label": "Connectivity comparison",
         "columns": ["Measure", "Original", "Current"],
         "rows": [[label, before, after] for label, before, after, _ in comparisons]},
        {"id": "CH-T2", "label": "Current critical locations · one-based coordinates",
         "columns": ["Rank", "Row", "Column", "Pieces", "Cells per piece", "Pairs separated"],
         "rows": _ranking(cuts)},
        {"id": "CH-T3", "label": "Surviving regions",
         "columns": ["Region", "Cells", "Original region", "Original cells", "Pieces from original"],
         "rows": [[i, n, ancestors[i], old_sizes[ancestors[i]], children[ancestors[i]]]
                  for i, n in sizes.items()]},
        {"id": "CH-T4", "label": "Map inputs", "columns": ["Source", "Threshold", "Unsurveyed"],
         "rows": [[source, threshold, unknown]]},
        {"id": "CH-T5", "label": "Original critical locations",
         "columns": ["Row", "Column"], "rows": [[r + 1, c + 1] for r, c in old_cuts]},
    ]
    if "bounds" in payload:
        tables.append({"id": "CH-T6", "label": "WGS84 grid edges",
                       "columns": ["West", "South", "East", "North"],
                       "rows": [list(payload["bounds"])]})

    headline = (f"{source} · Suitable cells: {len(labels)}. Connected regions: {len(sizes)}. "
                f"Single-cell cuts: {len(cuts)}.")
    if blocked:
        headline += f" Cells blocked: {len(blocked)}. Additional fragments: {extra}."
    return {
        "title": "Critical Habitat Detector", "headline": headline, "metrics": metrics,
        "tables": tables,
        "charts": [chart("CH-C1", "Original suitability", lambda r, c: grid[r][c]),
                   chart("CH-C2", "Current region ID (0 outside)", lambda r, c: labels.get((r, c), 0))],
        "citations": [
            {"id": "CH-S1", "kind": "input", "label": source,
             "value": f"{rows} × {cols}, HSI ≥ {threshold}, {unknown} unknown, {len(blocked)} blocked",
             "detail": "CH-C1 holds suitability. Known suitable cells outside CH-C2 are blocked."},
            {"id": "CH-S2", "kind": "computation", "label": "Four-neighbour DFS",
             "value": "https://epubs.siam.org/doi/abs/10.1137/0201010",
             "detail": "Tarjan (1972). Count DFS roots, their subtree sizes and cut vertices. "
                       "CH-T2 ranks by the sum of products of distinct surviving piece sizes."},
            {"id": "CH-S3", "kind": "computation", "label": "Change from the original map",
             "value": f"Cells {len(original)} → {len(labels)}, maximum {previous} → {largest}",
             "detail": "100 × (original − current) / original, unknown if zero. "
                       "Sum surviving pieces beyond the first per original region (CH-T3)."},
            {"id": "CH-S4", "kind": "computation", "label": "Current graph only",
             "value": "1,000 × perf_counter difference",
             "detail": "Iterative DFS and split sizes, excluding graph construction, sorting ranks and I/O."},
        ],
        "assumptions": ["Equal-area cells. Movement can cross a shared side in either direction.",
                        "Unknown cells remain unsurveyed and cannot connect regions in this model.",
                        "A simulated obstruction prevents all movement through the chosen cells."],
        "limitations": ["Structural connectivity alone cannot predict animal behaviour. "
                        "Species-specific movement and field data are needed.",
                        "The ranking measures single losses. Multiple non-critical removals can split a region.",
                        "Synthetic maps are teaching examples. Custom suitability scores are unverified."],
        "gates": [{"id": gate, "state": "open", "reason": "Outside spatial connectivity analysis."}
                  for gate in ("molecular-comparison", "crispr-design-specificity")],
    }
