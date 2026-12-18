# DREAMON

**Conservation decision-support workbench for genetic rescue and ecological rewilding**

YCCE HackKumbh 2026 · Track SDG-02 · *Genetic Rescue of Endangered and Extinct Species*

A species has bottlenecked to **12 surviving individuals**. Two clocks run at once:
random mating inside 12 founders erodes genetic diversity and traps deleterious
mutations, while a **+2.5 °C** warming shock shrinks suitable habitat and lowers
carrying capacity. DREAMON takes unseen DNA and a climate stress **live**, runs real
computation — no hardcoded answers, no language-model arithmetic — and tells a
conservation team whether an intervention actually helps.

Runs fully offline. No API key, no network call, no build step, no Docker.

---

## Quick start

```bash
python server.py                 # then open http://127.0.0.1:8765
```

The dashboard opens on **Habitat map**, with the landscape labelled as a simulated
example. Move the two sliders, choose **Run comparison**, and the Before and After
maps are drawn side by side.

```bash
python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42   # one-command evaluator
python -m pytest tests/ -q                                             # 100 tests
python scripts/benchmark.py                                            # measured benchmarks
```

Requires Python 3.12+ with `numpy`; verified on Python 3.14.0. Everything else is
the standard library. No build step, no `npm install`, no API key, no network call.

Set `DREAMON_PORT` to serve on a different port. The server binds `127.0.0.1` only.

---

## The dashboard

One screen covers everything. The left rail holds every view, and the Inspector
uses that same rail rather than a separate screen.

| Group | Views |
|---|---|
| Maps and tools | Habitat map · Find weak links · Reconnect habitats |
| Science modules | Coupled workbench · Comparative genomics · CRISPR safety · Genetic-rescue optimizer |
| Audit | Inspector |
| History | Every saved run, newest first |

Each view opens with the question it answers, in the words a conservation officer
would use, and a couple of sliders for the inputs that carry the story. The full
model form sits under **Advanced settings and full model inputs**; the seed lives
there too. Each slider has a `?` that opens a plain-English note beside it.

A result is shown in this order:

1. **One plain-English sentence** composed from that run's own measured numbers —
   *"About 2,480 km² of this landscape could support wildlife today. Under the
   warmer, drier scenario that falls to 1,044 km². That is 1,436 km² less — about
   58% of what wildlife has today."*
2. **A note on what is unknown**, naming the count of unsurveyed cells.
3. **The provenance line**: run id, seed, UTC timestamp, duration, engine, digest.
4. **Before and After maps**, equal in size, on one shared 0–1 colour scale, under
   a single legend that also explains the hatching.
5. **Show evidence** — closed by default, holding every measured number, the other
   charts, the tables, the assumptions, the limitations, the gates and every source.

Nothing technical is deleted; it is moved behind one disclosure. **Export this run
as JSON** and **Question this run in the Inspector** sit beside the plain answer.

### Three worked examples

**1. Where could wildlife still live?** (Habitat map)
Set *Warmer by* to 3.2 °C and *Rainfall change* to −22 %, then **Run comparison**.
Suitable habitat falls from 2,480 km² to 1,044 km²; 57 cells stay hatched because
they were never surveyed, and they are excluded from both totals rather than
counted as loss.

**2. Which places hold the habitat together?** (Find weak links)
**Find weak links** deletes every suitable cell in turn and reports the cells whose
loss alone splits a patch — on the default landscape, 7 of 342. **Remove the worst
weak link** re-runs with that cell destroyed: the network breaks into one more
piece and the largest connected area drops. **Restore it** returns the identical
numbers, because the landscape comes from the same seed.

**3. How do we reconnect what is left?** (Reconnect habitats)
**Plan corridors** routes least-cost strips between separated patches. On the
default landscape it offers 3 compatible corridors: restoring 12 km² joins 4
patches into one and grows the largest connected habitat by 40 km² — 3.33 km²
connected for every km² restored. A route is only offered when every cell on it
already clears the compatibility floor, and no route is ever planned through
unsurveyed ground.

---

## What it does

Four stages, coupled — each consumes the previous stage's measured output rather
than a re-typed number.

```
Unseen ortholog FASTA pair + genome FASTA + climate shock (+2.5 C)
   |
   v
[1] genomics     k-mer anchor -> banded Needleman-Wunsch -> 6-frame codon scan
   |             separates FIXED NONSYNONYMOUS edits from synonymous drift
   |             --> deleterious_load, candidate loci, healthy donor alleles
   v
[2] crispr       PAM scan -> on-target score -> pigeonhole off-target index (0-4 mm)
   |             exact coordinates, strand, per-position mismatch offsets
   |             --> safe multiplex set, rescue_efficiency, offtarget_penalty
   v
[3] habitat      HSI grid baseline vs +2.5 C, patches, connectivity, carbon
   |             --> k_baseline, k_warmed, thermal_stress
   |             (weaklinks and corridors read this same grid; see below)
   v
[4] population   12 founders, 50-100 generations, paired Monte Carlo, four arms:
                 A random mating (mandatory baseline)
                 B minimum-kinship optimal contribution
                 C  B + CRISPR allele rescue, carrying the off-target cost
                 D  C under the warmed carrying capacity and thermal stress
```

### Headline measured results

| | Measured |
|---|---|
| Planted functional edits recovered | **12/12** at exact nt coordinates |
| Planted off-target sites recovered | **11/11** at exact coordinates |
| Planted decoy guides flagged HIGH | **2/2** |
| Alignment speedup (2,400 nt) | **10.3×** faster, **23.5×** less memory, identical alignment |
| Off-target scan speedup | **65×**, provably lossless |
| Optimal pairing beats random mating | **5/5** independent seeds |
| Extinction risk, seed 42 | 85.0% (random) → 20.0% (pairing) → **0.0%** (rescue) |
| End-to-end coupled run | ~9.2 s |

Full numbers and honest gaps: **[`EVAL_REPORT.md`](EVAL_REPORT.md)**.

### The two habitat tools

Both read the habitat module's grid through its own functions, so they add no
ecology of their own and change none of its calculations.

| Tool | What it computes | How |
|---|---|---|
| **Find weak links** | Every suitable cell whose deletion alone raises the patch count of its component, ranked by how much habitat it would cut off | Exhaustive single-cell deletion with a local flood fill — not a heuristic |
| **Reconnect habitats** | Least-cost corridors joining separated patches, with the land to restore and the connectivity gained | Dijkstra over 4-neighbour cells, cost `1 − suitability`, grown outward from the largest patch |

Two rules both tools keep:

- **Unknown ground is never built on.** Unsurveyed cells act as barriers, never
  join a patch, and no corridor is routed through them. A corridor may well exist
  there — it cannot be claimed from a survey that was never done.
- **A corridor is only offered when it is plausible.** Every cell on an offered
  route already scores at or above the stated compatibility floor, and a restored
  cell is credited with exactly the suitability threshold and no more, so the
  reported gain is a floor rather than a best case. Routes that fail the test are
  listed separately as unreachable, not quietly dropped.

---

## Why you can trust a number on screen

- **Every metric cites its source.** Click the `GN-S4`-style chip next to any figure
  and the evidence drawer shows the exact formula, parameter and input behind it.
  A test asserts that every metric cites a citation that actually exists.
- **Reproducible by digest.** Each run carries a SHA-256 `inputs_digest` over
  `{feature, seed, payload}`. Re-run and the digest matches; only the run id and
  timings differ. Saved runs are immutable.
- **Unknown is never zero.** A cell that could not be computed renders as `unknown`
  (hatched on maps), never as `0`. Unsurveyed habitat is excluded from area totals
  instead of being counted as loss.
- **Gates must carry evidence.** A module may only claim a scientific gate is `met`
  if it supplies the measurement proving it — `shared/envelope.py` refuses the run
  otherwise.
- **The Q&A box cannot invent.** It answers only from the selected run's stored
  facts by deterministic keyword retrieval. No model, no key, no inference. Ask it
  something the run does not contain and it returns nothing rather than a guess.

---

## Repository layout

```
server.py              local HTTP server, module dispatch, immutable runs, grounded Q&A
run_eval.py            single-command offline evaluator
shared/envelope.py     dreamon.result.v1 envelope, SHA-256 digest, gate validation
shared/bio.py          FASTA, translation, ORF, k-mer index, banded + naive alignment
features/
  pipeline/            coupled four-stage workbench (default tab)
  genomics/            comparative diff engine
  crispr/              multiplex safety designer
  population/          four-arm genetic-rescue optimizer
  habitat/             ecological digital twin (default view: Habitat map)
  weaklinks/           Find weak links - bridge cells in the habitat network
  corridors/           Reconnect habitats - least-cost compatible corridors
web/
  index.html           the shell: one rail, one main region, skip link
  app.js               dashboard logic: views, dials, plain answers, Inspector
  dashboard.css        palette, type and layout for the dashboard
  styles.css           the component styles the shared renderers rely on
  shared/              SVG charts, metric and table renderers, form controls
data/                  cached offline fixtures with planted ground truth
scripts/               benchmark.py, make_fixtures.py
tests/                 100 unit, integration, negative and repeatability tests
docs/                  architecture, contract, decisions, teammate guides
```

---

## Honest scope

- `data/` holds **synthetic fixtures with planted ground truth**, generated by
  `scripts/make_fixtures.py` — **not** NCBI downloads, and nothing claims otherwise.
  Planted truth is what makes a "12/12 recovered" claim auditable. Judge-supplied
  FASTA runs through the identical code path.
- On-target and specificity scores are **transparent declared-weight
  reimplementations of the published model form** — not Doench Rule Set 2, not the
  published CFD matrix. They rank guides on a given input and are not calibrated to
  experimental cutting efficiency.
- Habitat terrain is **generated, not surveyed**. The scoring code transfers to real
  rasters unchanged; the inputs do not.
- Demographic rates are user inputs, not measured values for any species.
- **Find weak links tests single-cell losses only.** Two cells lost together can
  split a network that neither splits alone, and that case is not searched.
  Movement is 4-neighbour and binary, which understates real connectivity.
- **Corridors are grown greedily** outward from the largest patch, which is not
  proven to be the cheapest possible set overall. Cost is suitability distance
  only: land price, ownership, roads and human use are not represented at all,
  and in practice those usually decide what is possible. No species, dispersal
  distance or home range is fitted, so a corridor connected on this grid may
  still be unusable by the animal in question.
- **The plain-English sentence is composed in the browser** from metrics the
  backend computed. It rounds for readability; the exact values are under
  *Show evidence* and in the exported JSON.

This is a prototype for conservation staff and a decision-support tool, not a
validated scientific instrument. Nothing here should drive a laboratory or field
decision without wet-lab validation.

---

## Tests and verification

```bash
python -m pytest tests/ -q        # 100 tests, ~60 s
```

| Suite | Covers |
|---|---|
| `tests/test_contract.py` | The result envelope, digests, gate evidence, immutability |
| `tests/test_genomics.py` | Alignment, codon scan, planted-edit recovery |
| `tests/test_crispr.py` | PAM scan, on-target scoring, off-target recovery |
| `tests/test_population.py` | Paired arms, repeatability, rescue vs random mating |
| `tests/test_habitat_tools.py` | Bridge detection, removal and restore, corridor compatibility |
| `tests/test_integration.py` | Module registration, HTTP dispatch, path traversal refusal |

`tests/test_habitat_tools.py` checks the new logic against hand-built grids where
the right answer is known by inspection — a dumbbell whose neck is the only set of
bridges, a solid block with none, and a column of unknown cells that must separate
two patches. It also asserts that restoring a removed cell reproduces the original
numbers exactly, that no offered corridor cell falls below the compatibility floor,
and that no restored cell ever lands on unsurveyed ground.

### Verified in the browser

The dashboard was driven end to end with Playwright against a real Chrome, at
1440×900 and at 390×844, on 2026-12-18. **69 of 69 checks passed with a clean
console**, including:

- the app opens on Habitat map with the simulated-example label visible;
- all eight views share one rail, and the Inspector is one of them;
- a real comparison runs, the two maps are pixel-identical in size, sit on one
  row and share exactly one legend, and the 57 unsurveyed cells render hatched
  on each of the two maps;
- the plain-English answer contains no jargon term from the model;
- *Show evidence* starts closed and reveals 16 metrics and 13 sources when opened;
- the exported JSON is the run on screen — matching run id, seed and digest — and
  both km² figures in the plain sentence appear in the export;
- the worst weak link is removed, the result changes, and **Restore it** returns
  the original sentence character for character;
- every corridor offered is listed as compatible;
- the Inspector answers with cited facts and returns nothing for a question the
  run cannot answer;
- on a phone the rail collapses, the maps stack, and no view scrolls sideways.

A further **31 API checks** (`/api/features`, `/api/run`, `/api/runs`,
`/api/export`, `/api/ask`) confirm every registered module runs over HTTP, that
both habitat tools are registered and built, that exports match their runs byte
for byte, and that bad input is refused with a readable message.

---

## Team contributions

Module ownership follows `docs/ARCHITECTURE_V2.md` §4.

| Owner | Scope | Deliverable |
|---|---|---|
| **Member 1 — Genomics** | `features/genomics/`, `data/genomics/` | k-mer anchored banded alignment, codon scan, functional vs neutral separation on unseen ortholog pairs |
| **Member 2 — CRISPR** | `features/crispr/`, `data/crispr/` | PAM scan, on-target scoring, genome-wide off-target audit with exact mismatch coordinates |
| **Member 3 — Population** | `features/population/` | Four-arm paired Monte Carlo from 12 founders, minimum-kinship pairing, allele rescue under an off-target penalty |
| **Member 4 / Lead — Habitat, integration, UI** | `features/habitat/`, `features/weaklinks/`, `features/corridors/`, `features/pipeline/`, `server.py`, `web/`, `shared/`, `run_eval.py`, `scripts/`, `tests/`, docs | Ecological twin under warming, the two habitat tools, the coupled workbench, the server and result contract, the dashboard, the CLI evaluator and benchmarks |

Working agreements, branch hygiene and the commit convention are in
[`TEAMMATES.md`](TEAMMATES.md). In short: feature owners work inside their own
`features/<id>/` directory, and anything touching `server.py`, `shared/` or `web/`
goes through the lead so module registration never conflicts.

---

## Documentation

| Document | What it covers |
|---|---|
| [`EVAL_REPORT.md`](EVAL_REPORT.md) | Measured benchmarks, gates, baselines, honest gaps |
| [`docs/ARCHITECTURE_V2.md`](docs/ARCHITECTURE_V2.md) | System blueprint |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Why each engineering choice was made |
| [`docs/BUILD_PLAN_1230.md`](docs/BUILD_PLAN_1230.md) | Build plan and teammate onboarding |
| [`docs/dreamon/harness/CONTRACT.md`](docs/dreamon/harness/CONTRACT.md) | The module contract |
| [`docs/TEAM_GUIDE.md`](docs/TEAM_GUIDE.md) | How to add a module without collisions |
