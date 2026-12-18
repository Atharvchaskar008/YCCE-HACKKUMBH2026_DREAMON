# `corridor` — Least-Cost Wildlife Corridor & Connectivity Planner

**Owner Branch:** `feature/corridor`  
**Contract:** `dreamon.result.v1` / `v2` (`shared/envelope.py`)

---

## 1. The Problem in Plain English

Under `+2.5 °C` warming, `features/habitat/` measures how habitat suitability shrinks and fractures into isolated patches—lowering effective carrying capacity (`K_warmed`). Even with CRISPR-rescued founders (`features/population/`), small isolated subpopulations face extinction if individuals cannot disperse between patches.

`corridor` answers the next policy question for wildlife authorities: **Which exact minimum-cost land cells should be protected or restored to reconnect those fragmented patches, how much area (`km2`) does it take, and how much carrying capacity (`K`) is recovered?**

---

## 2. Method Chosen & What Was Rejected

- **Algorithm chosen:**
  1. **4-neighbor (or 8-way) Connected-Component Patch Labeling (`_label_patches`)** to identify viable suitable patches (`HSI >= suitable_threshold`).
  2. **Landscape Resistance Surface (`_cell_resistance`)** transforming suitability to movement cost: $R(r,c) = (1/\max(\text{HSI}, 0.02))^p$, combined with an elevation-climb penalty and **strict non-traversal of `None` (unsurveyed) cells**.
  3. **Multi-Source Dijkstra (`_dijkstra_patch_pair` using `heapq`)** between every pair of top viable patches ($O(V \log V)$ per pair, $V = R \cdot C$), paired with **Kruskal’s Minimum Spanning Tree (`_mst_links`)** to link the metapopulation at minimum total resistance.
  4. **Baseline Comparison (`_euclidean_bridge`)** evaluating a naive Bresenham straight-line corridor under the same adjacency rule.
- **What was rejected & why:**
  - *Circuitscape / random-walk current flow:* Requires solving dense $V \times V$ Laplacian linear systems; overkill for small 2D planning grids and harder to turn into discrete parcel coordinates.
  - *NetworkX / GDAL / `rasterio`:* Violates the repo’s zero-install stdlib-only policy (`CONTRACT.md`); `heapq` multi-source Dijkstra is ~50 lines of auditable stdlib Python.
  - *Straight-line Euclidean corridors:* Ignore steep terrain and crash straight through unsurveyed (`None`) barrier cells.

---

## 3. Files, Symbols, and Data Flow

- **Backend:** [features/corridor/feature.py](file:///c:/Users/USER/Desktop/ycce/YCCE-HACKKUMBH2026_DREAMON/features/corridor/feature.py)
  - Entry point: `run(payload: dict) -> dict`
  - Core helpers: `_sky_island_terrain`, `_parse_custom_grid`, `_label_patches`, `_cell_resistance`, `_dijkstra_patch_pair`, `_euclidean_bridge`, `_mst_links`
  - Read-only reuse of `features.habitat.feature` (`_parse`, `_terrain`, `_suitability`) for physical temperature/precipitation lapse-rate scoring.
- **Frontend:** [features/corridor/panel.js](file:///c:/Users/USER/Desktop/ycce/YCCE-HACKKUMBH2026_DREAMON/features/corridor/panel.js)
  - Exports `renderForm(host)` and `renderResult(host, result)` using `web/shared/ui.js`, `charts.js`, and `render.js`.
- **Fixture:** [data/corridor/planted_corridor_scenario.json](file:///c:/Users/USER/Desktop/ycce/YCCE-HACKKUMBH2026_DREAMON/data/corridor/planted_corridor_scenario.json) (`6x8` grid with an unsurveyed barrier + high-elevation ridge vs. low-cost valley pass).
- **Tests:** [tests/corridor/test_corridor.py](file:///c:/Users/USER/Desktop/ycce/YCCE-HACKKUMBH2026_DREAMON/tests/corridor/test_corridor.py)

**Data flow:** Landscape (`sky_island`, `habitat_coupled`, or uploaded `custom_grid_json`) $\rightarrow$ Warmed HSI + Elevation $\rightarrow$ Patch Labeling $\rightarrow$ Pairwise Multi-Source Dijkstra $\rightarrow$ Kruskal MST $\rightarrow$ Before/After Connectivity & Effective $K$ + `handoff` dictionary.

---

## 4. Assumptions & Known Limitations

- **Assumptions:** Resistance scales as $(1/\max(\text{HSI}, 0.02))^p$; slope climb scales linearly with $|\Delta\text{elev}| / (100 \cdot \text{cell\_km})$; protecting a corridor cell lifts its local suitability above `suitable_threshold`.
- **Limitations:** Does not model road crossings, fences, or land acquisition prices unless encoded in an uploaded `custom_grid_json`; evaluates a static `+dT` snapshot rather than seasonal migration timing.

---

## 5. Verified Test & Benchmark Outcomes

Executed `python -m unittest discover -s tests/corridor -v` — **12/12 tests passed (`0.163s`)**:
1. **`test_coupled_habitat_run_and_determinism`**: Byte-identical outputs for identical seeds (`20260101`), valid `CO-S*` citations on every metric, Dijkstra cost ≤ straight-line cost, and `shared.envelope.wrap()` v2 gate validation pass.
   - Measured default `sky_island` (`+2.5 °C`, `24x32`): **4 viable patches**, **3 MST corridors** (`14` cells, `56.0 km2`), connectivity **`0.9112 -> 0.9779`**, effective $K$ **`55 -> 62`** (`+7` individuals), `6.7%` resistance savings on surveyed straight-line pairs (with 1 straight-line link blocked as `"unknown"`), runtime **`18.38 ms`**.
2. **`test_planted_valley_beats_ridge_and_avoids_unknowns`**: On `planted_corridor_scenario.json`, Dijkstra routed around the `1200–1400 m` ridge and `null` barrier through the `row 4` valley (`cost = 239.0313` vs. straight-line `679.2969`), raising connectivity `0.5 -> 1.0` and $K$ `2 -> 7`.
3. **`test_three_patch_kruskal_mst_drops_redundant_cycle`**: Deterministic 3-patch triangle proves Kruskal MST selects exactly $P-1 = 2$ links and skips the redundant 3rd cycle edge.
4. **Mode, buffer, boundary & scale checks (`9` more tests)**: Covers `habitat_coupled` mode, `allow_diagonal=True` (8-way), `corridor_buffer=1` (skipping adjacent `None` cells), `1`-patch `"partial"` gate, `all-unknown` barrier (`state="open"`), string `"unknown"` handling, max-scale `40×50` (`2,000`-cell) latency `< 1000 ms`, and `9` invalid-input `ValueError` cases.

---

## 6. One Real Bug We Caught & Fixed

During initial testing of `planted_corridor_scenario.json`, **8-way Dijkstra (`allow_diagonal=True`)** stepped diagonally across `(2,0) -> (3,1)`, while **`_label_patches()` checked 4-way connectivity**. As a result, the restored corridor left a diagonal gap and `connectivity_after` dropped (`0.4444`) instead of unifying to `1.0`. Additionally, the straight-line baseline initially used diagonal steps while 4-way Dijkstra could not.
- **Fix:** Unified both patch labeling and `_euclidean_bridge()` to respect the exact same `allow_diagonal` adjacency flag (defaulting to 4-way cardinal steps matching `features/habitat/feature.py`), restoring the exact invariant `dijkstra_cost <= euclidean_cost` and `connectivity_after == 1.0`.

---

## 7. Five Questions Expected From Judges (and Crisp Answers)

1. **Why use Dijkstra + Kruskal MST instead of an AI/RL pathfinder?**  
   Dijkstra guarantees the mathematically exact global optimum on non-negative edge weights in $O(V \log V)$ (`~18 ms`), is 100% deterministic, and every step is auditable back to cell elevation and HSI.
2. **How do you handle missing survey data?**  
   `None` cells are treated as hard non-traversable barriers—never imputed as `0`—and we verify this via `test_all_unknown_barrier_blocks_cleanly` and the `unknown-barrier-isolation` gate.
3. **Why did you default to 4-way movement instead of 8-way?**  
   Because `features/habitat/` defines patches by 4-neighbor connectivity; using 4-way movement ensures a 1-cell-wide corridor actually merges patches without diagonal corner-cutting across unknown barriers.
4. **Can we feed real satellite/GIS habitat grids at demo time?**  
   Yes—`panel.js` includes a JSON upload field (`custom_grid_json`) accepting any `suitability_grid` (`[0, 1]` or `null` for unknown) and optional `elevation_grid`.
5. **What does this add to DREAMON that `habitat` and `population` don’t already do?**  
   `habitat` diagnoses fragmentation (`K` drops under `+2.5 °C`); `corridor` prescribes the minimum-land restoration plan (`km2` + exact coordinates + ROI) to recover `K` before running population rescue.
