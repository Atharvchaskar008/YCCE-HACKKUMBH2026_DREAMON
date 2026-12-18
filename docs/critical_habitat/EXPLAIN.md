# Critical Habitat Detector
## Wildlife connectivity and fragmentation analysis

A habitat is a place that supplies what a species needs to live. A forest can still have plenty of suitable land after construction, yet animals on one side may lose access to food or shelter on the other. Breaking a connected area into separate pieces is called **fragmentation**. An area total alone misses this change.

DREAMON asks a precise question. **Which single cells would split a connected region if we blocked them?** We can also draw a whole road and measure the effect of that particular set of cells.

## Run the demo

Use a terminal at the repository root with Python 3.12+ and the project's usual environment. The detector itself uses only the Python standard library and the existing habitat module.

```powershell
python -m features.critical_habitat.preview
```

Leave it running. Open [the interactive map](http://127.0.0.1:8766/features/critical_habitat/preview.html) or [the whole workbench](http://127.0.0.1:8766/). If the port is busy, set `$env:DREAMON_PORT = '8771'` first and follow the printed link. The preview registers the panel in memory. Use **Export current JSON** before stopping with Ctrl+C. The preview stores runs temporarily.

1. Start with **Single bridge**. The selected cell is row 2, column 4. The two squares each contain nine suitable cells. One central cell joins them.
2. Choose **Remove Selected Location** and **Compare Before and After**. Read the numbers below. Select the red cell and restore it. The original numbers should return.
3. Choose **Continuous forest** and **Analyse Habitat**. Choose **Simulate Highway**. Drag from the top of column 5 to the bottom. Release. You should see two groups of 20. Click the middle red cell (row 3, column 5) and choose **Underpass · Blue** or **Overpass · Purple** in the popup. Click **Simulate Wildlife Crossing** to see a blue tunnel or purple bridge appear on the road. The two yellow cells are the approaches.
4. **Reset Simulation** clears all changes. **Simulate Deforestation** clears suitable cells in a 3×3 brush around each selected position. A drag counts as one edit on release. Use Inspect to select without painting. Arrow keys move the cursor and Enter applies the active brush.
5. Try **Alternative routes**. Remove the top crossing, then the bottom crossing. The second loss matters because the first eliminated the detour. **Fragmented forest** starts with four regions. **Survey gaps** shows hatched cells that remain unknown.

| Single bridge measurement | Original | Middle cell blocked |
|---|---:|---:|
| Suitable cells | 19 | 18 |
| Regions | 1 | 2 |
| Largest region | 19 | 9 |
| Critical locations | 3 | 0 |
| Area lost | 0% | 5.2632% |
| Largest region lost | 0% | 52.6316% |
| Extra fragments | 0 | 1 |

A small area change has a large effect on reachability. The 52.6316% measures the change in the **largest connected group**. Only one cell of physical habitat was removed.

## What the crossing changes

The intact forest has 45 suitable cells. The highway takes five, leaving 40. A crossing gives the two groups of 20 a route to each other. The largest connected region grows from 20 to 40, while the road still occupies five cells. **The area loss stays at 11.1111%.** The bridge marks a movement link. It adds no habitat area.

For the judges, try saying “Each of these five sites connects the same two groups. We show the middle one first. Watch the largest connected group double when I open the passage. The road stays on the map. We would need a field assessment to choose between an underpass and a green bridge.”

Click a road cell or press Enter on it in Inspect mode to check that exact site. Escape or a click outside closes the popup. The button below the map uses the first ranked site. A new crossing animates once unless reduced motion is enabled. Select the crossing and use **Remove Selected Location** to close the crossing while keeping the road. **Restore Selected Location** removes the road cell itself, returning the habitat count to 41. **Reset Simulation** returns to 45. The comparison map always shows the unedited source on the original side.

The detector considers only simulated highway cells bordering at least two different current regions. A passage joins all its suitable side neighbours in both directions. For each candidate, treat each neighbouring region as one node. Joining k different regions replaces them with one, so the total drops by k − 1. Rank by this drop, then by the number of previously separated cell pairs reconnected (the same pair formula used for cuts below). All five demo sites reconnect 20 × 20 = 400 pairs. For ties, show the cell closest to the grid centre, then the earliest row and column. This ordering carries no engineering significance.

An independent BFS on a temporary graph checks the first candidate before display. Applying the passage runs Tarjan again. The success message requires fewer regions than the same road with crossings closed and no remaining splits of original regions. If one cell cannot help, assess a wider corridor or a different alignment. Existing corridors without roads get protection advice.

## Data and API

Pick one source. The five maps in [synthetic.json](../../data/critical_habitat/synthetic.json) are invented examples for teaching. They contain inputs only. The two DREAMON options call the existing habitat feature with the chosen seed and threshold and its other defaults. Its baseline and stressed charts contain synthetic Habitat Suitability Index (HSI) scores. A larger score means the model considers the cell more suitable. No survey is implied.

A custom grid is a rectangular JSON array of numbers from 0 to 1. Use `null` for unknown. Paste `[[1,0.5,1],[1,null,1]]` to try it. In custom mode you may also supply an object with `grid` and `bounds` fields. Bounds are WGS84 outer edges in west, south, east, north order. The panel interpolates cell centres on a regular north-up grid. It rejects reversed or out-of-range bounds. Supply no coordinates if the map has no geographic reference. Area percentages assume equal cell areas, so wide latitude ranges need an equal-area preprocessing step.

For a custom grid with valid WGS84 bounds, **Open in Google Maps** opens the selected cell centre in a new tab. Clicking the link shares those coordinates with Google. Use only public or approved locations. No map request is needed for analysis. The built-in synthetic examples have no real locations. The link follows [Google's Maps URL format](https://developers.google.com/maps/documentation/urls/get-started).

The local server accepts this JSON at `POST /api/run`. The direct Python entry point is `features.critical_habitat.feature.run(payload)`.

```json
{
  "schema": "dreamon.request.v1",
  "feature": "critical_habitat",
  "seed": 20260101,
  "payload": {"demo": "bridge", "suitable_threshold": 0.5, "removed": [[1, 3]]}
}
```

Use **zero-based** removal indices in the API. The panel and rankings count from one. Choose `demo` (bridge, alternatives, continuous, fragmented or unknown), `habitat` (baseline or stressed) or `grid`. Omitting the source selects bridge. The threshold is inclusive, defaults to 0.5 and must be between 0.01 and 0.99. Grids must be nonempty and contain at most 40,000 cells. A grid with zero suitable cells is valid. Only known suitable locations can be blocked. Bad input raises ValueError and returns HTTP 400.

Each edit sends the original source with zero-based coordinate lists. Use `removed` for ordinary losses, `highway` for road cells and `crossings` for the passable subset of the road. Omit the last field to close all passages. Older saved runs without road information are treated as ordinary removals. The demo payload with the crossing open is

```json
{"demo":"continuous","highway":[[0,4],[1,4],[2,4],[3,4],[4,4]],"crossings":[[2,4]],"overpasses":[[2,4]]}
```

The original grid stays unchanged. The workbench summary, evidence drawer and Q&A stay on their selected saved run. Use **Export current JSON** for the live evidence and complete tables. The server wraps each result in dreamon.result.v1 with a seed and input digest. CH-C1 records HSI. CH-C2 records region IDs, zero outside habitat and null for unknown. CH-T1 compares counts, CH-T2 ranks cuts, CH-T3 traces each surviving region to its original, CH-T4 describes inputs, CH-T5 lists original cuts and optional CH-T6 gives bounds. CH-T7 stores road and crossing positions, CH-T8 ranks current candidates and CH-T9 compares the same road with and without the active crossings. Tables use one-based locations.

The optional `overpasses` list marks a subset of `crossings` as bridges. The rest are underpasses. Both types use the same connectivity model. CH-T7 retains the chosen structure for each site.

## From a forest to a graph

A graph is a set of points called nodes and connections called edges. Each known suitable cell becomes a node. Adjacent suitable cells sharing a side get an edge that works in both directions. A path is a sequence of edges. A component is a maximal group whose members can reach each other by paths. Each component is one region. Unknown cells cannot establish a path and never count as lost habitat.

Depth-first search (DFS) walks along one path until it runs out of new neighbours, then steps back. Starting again at every unvisited node covers disconnected forests. The first node of each search is a root. Counting roots gives the region count. Counting nodes reached from a root gives its region size.

An **articulation point** is a node whose removal increases the number of components. Tarjan's method records two numbers per node.

- **Discovery** is the order in which the search first visits this node.
- **Low** is the earliest discovery reachable by moving down its DFS tree and using at most one back edge to an ancestor. The edge straight back to the parent is excluded.

When a child finishes, its parent absorbs its size and minimum low value. If low(child) ≥ discovery(parent), that child's group cannot reach an earlier ancestor without passing through the parent. Removing the parent separates that group. Equality counts because reaching the removed parent itself offers no escape. Add any remaining parent-side cells as one more piece. The root has no parent side. It needs at least two DFS children to split. DFS would have discovered one child through the other if those groups were still connected.

## Measuring impact

Suppose removing one location leaves pieces with sizes s₁, s₂, … in its old region. Count each pair of surviving cells that used to be connected and now lies in different pieces. The score is the sum of sᵢ × sⱼ over i < j. Equivalently, subtract the sum of squared sizes from the square of the total and divide by two. Higher scores rank first. Equal scores share a rank, with row and column deciding display order.

The middle gives 9 × 9 = **81 pairs**. Either entrance gives 8 × 10 = **80 pairs**. This explains all three yellow cells. The score excludes the removed cell and all previously disconnected groups. It measures mathematical connectivity and has no probability interpretation.

For area and largest-region loss, compute 100 × (original − current) / original. A zero denominator gives **unknown**. The largest region is the maximum size at each stage, even if a different region becomes largest. For each original region with k surviving pieces, count max(0, k − 1) extra fragments. Sum these counts. This still detects a split if an unrelated region vanishes during the same edit.

## Engineering choices and code tour

Python fits the existing server and result format. Java could implement the same algorithm but would introduce another runtime and an integration step. DFS gives the ancestor relationships and finishing order needed for low values. Breadth-first search (BFS) explores neighbours in layers and provides a simple independent check. Machine learning would require training evidence and cannot improve on an exact answer to this graph question.

| Function | Job |
|---|---|
| _number, _validate | Reject malformed values, shapes, coordinates and removals. Build a fresh set of blocked nodes. |
| _source | Read local JSON with pathlib and json, accept a custom grid or extract existing habitat scores. |
| _graph | Link each eligible cell to earlier neighbours in both directions. |
| _tarjan | Use an explicit stack and collections.defaultdict to find components, cut nodes and piece sizes without recursion. |
| _pairs, _ranking | Compute pair loss, sort and preserve ties. |
| _locations, _connect | Validate positions and add movement links on a copy of the graph. |
| _candidates, _count_regions | Rank trial crossings and independently count regions by BFS. |
| _loss, run, chart | Guard division, count descendants with Counter and assemble evidence, tables and grid charts. |
| renderForm, read callback | Build shared controls and validate the selected input. |
| decode, describe | Read saved charts and tables and explain cell status and optional coordinates. |
| mapView, draw, reveal, hit | Draw visible Canvas cells and translate pointer positions to grid coordinates. |
| paint, finish | Fill gaps along a drag and submit one set of changed cells. |
| renderResult, render, select, edit | Maintain selection, show the comparison and request a new result for each edit. |
| preview.main | Start the existing loopback handler with a temporary run store. |
| bfs, brute, measure, benchmark | Use a deque as a queue, try every removal and compare measured median times. |

The panel uses plain JavaScript, Canvas and DREAMON's shared controls and CSS variables. No external service, new runtime package or build step is needed.

Let N be all grid positions, V suitable nodes, E undirected edges and A critical nodes. Reading the grid takes O(N). Each node enters and leaves the stack once and each edge is examined twice. Detection takes **O(V + E) time and space** with at most four neighbours per node. The original and edited scans change the constant factor. Sorting ranks adds O(A log A) time. Grid output uses O(N) space. Brute force takes O(V × (V + E)) time for the repeated searches.

For H highway cells, inspecting their neighbours takes O(H). Ranking C candidates takes O(C log C). The independent trial uses one additional O(V + E) traversal. Tests also compare every candidate with a physical reopening on all 512 possible 3×3 road patterns.

## Verification and timings

From the repository root with pytest and the project's NumPy available, run these commands.

```powershell
python -m pytest tests/critical_habitat -q
python -m pytest tests -q
python -m tests.critical_habitat.benchmark
```

Windows, Python 3.13.12, pytest 8.4.2. The feature run passed **51 tests in 0.68 s**. The full suite passed **144 tests in 88.93 s**. One test enumerates all 512 binary 3×3 maps. It checks region sizes, the complete cut set and surviving piece sizes against actual removals and BFS. Other tests cover the two existing habitat scenarios, a 40,000-node corridor, nulls, invalid inputs, resets, ties and reproducibility. Chrome checks covered the standalone preview, workbench, bridge removal, restoration, comparison, keyboard deforestation, a dragged highway, crossing simulation, closure and reset.

The benchmark builds a square with a vertical barrier and one gap. Both methods use the same graph and must return identical sets. These are median milliseconds over five calls per method, using time.perf_counter() differences multiplied by 1,000.

| Grid | Nodes | Cuts | Tarjan | Repeated BFS |
|---|---:|---:|---:|---:|
| 10×10 | 91 | 3 | 0.1480 | 2.3561 |
| 20×20 | 381 | 3 | 0.5319 | 61.0303 |
| 30×30 | 871 | 3 | 2.0700 | 289.3915 |

The dashboard times the current DFS including piece sizes. It excludes graph construction, baseline comparison, sorting ranks, HTTP and rendering. Only timing is marked volatile. Machine load affects the readings.

## Applications and limits

A planner could compare proposed road alignments or shortlist sites for field surveys or crossing studies. A real road may remain passable. Different species may fly, swim, tolerate open ground or avoid apparently suitable land. The grid omits movement costs, seasons, population size and behaviour. Resolution and missing surveys can create apparent bottlenecks. Confirm candidate sites with local experts, species-specific observations and movement data before making decisions.

## Thirty-second presentation

> Imagine a forest with 19 usable squares. I remove just one. Eighteen remain, but the largest connected area falls to nine. DREAMON finds these vulnerable locations using a depth-first search, then ranks them by how many pairs of places lose contact. I can draw a road, compare the pieces and restore the land. We checked every possible three-by-three map independently. The result gives conservation teams places to investigate in the field.

## Judge questions and short answers

1. **Can a large forest be poorly connected?** Yes. Two large patches may share only a narrow passage.
2. **Why are three locations critical in the single-bridge example?** Every route must use both entrances and the middle.
3. **Why does the middle win?** The balanced split disconnects 81 pairs. Each entrance disconnects 80.
4. **Could a cell with two neighbours be safe?** Yes. Its neighbours may meet by another path.
5. **Does a high degree prove importance?** No. Four neighbours may all connect around the cell.
6. **Is a corner touch enough?** No. The existing model permits shared sides only.
7. **What if movement is one-way?** We would need a directed reachability model and a different test.
8. **Why ignore the parent edge?** It is the same undirected edge used to arrive and offers no detour.
9. **Why does equality in the low test count?** A path back to the deleted cell cannot bypass it.
10. **Why treat a root differently?** It has no parent-side piece to separate from its children.
11. **Can the answer depend on DFS order?** Discovery numbers can change. The set of true cuts is fixed by the edges.
12. **Can removing one node produce four pieces?** Yes. Remove the centre of a plus sign with four isolated arms.
13. **Can removing a cell reduce the region count?** Yes. An isolated cell disappears completely.
14. **Why track parent regions?** A new split and the disappearance of a separate region can cancel in the total count.
15. **Could two individually harmless changes split the forest?** Yes. Block both alternatives in a two-route map.
16. **Can we add individual scores to measure a road?** No. Overlap and lost detours change the result. Recompute the whole edit.
17. **Is the pair count a count of animals?** No. It counts pairs of reachable locations.
18. **Does a score of zero mean the cell is expendable?** No. It might supply unique food or shelter.
19. **How does an unknown differ from zero?** Zero is a measured or assigned score. Unknown has no score and stays hatched.
20. **What happens if the whole grid is unknown?** There are zero confirmed nodes. Both percentage losses are undefined.
21. **Can the threshold change the answer?** Yes. A borderline cell can complete a second path. Try several plausible thresholds.
22. **Why cap grid size with a linear algorithm?** JSON, browser memory and saved copies also consume resources.
23. **Why avoid recursive DFS?** A long corridor can exceed Python's call stack. An explicit stack handles that case.
24. **Does the benchmark prove linear complexity?** No. The traversal argument proves the bound. Timings describe these runs.
25. **How independent is the verifier?** It shares the graph but uses actual deletion and BFS without low values. Habitat parity tests also check conversion.
26. **Is an articulation point the same as a bridge edge?** One removes a node. The other removes a connection between nodes.
27. **What would validate a real corridor?** Compare predicted routes against independent field observations for the target species.
28. **Why does runtime vary with a fixed seed?** The seed controls terrain. Processor scheduling and other workloads affect elapsed time.

## References

- Robert Tarjan (1972), [Depth-First Search and Linear Graph Algorithms](https://epubs.siam.org/doi/abs/10.1137/0201010), SIAM Journal on Computing 1(2), 146–160. Foundation for the DFS and biconnectivity method.
- Nick M. Haddad and colleagues (2015), [Habitat fragmentation and its lasting impact on Earth's ecosystems](https://pubmed.ncbi.nlm.nih.gov/26601154/), Science Advances 1(2), e1500052. Ecological motivation for studying fragmentation. The paper does not calibrate these synthetic maps.
- [DREAMON habitat source](../../features/habitat/feature.py) defines the generated HSI, threshold and four-neighbour patch rules. [Owner registration](PROGRESS.md) contains the single server entry.
