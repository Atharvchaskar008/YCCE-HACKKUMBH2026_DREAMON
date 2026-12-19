# DREAMON

**Conservation Genomics, CRISPR Safety & Ecological Decision-Support Workbench**  
YCCE HackKumbh 2026 · Track SDG-02 · *Genetic Rescue of Endangered and Extinct Species*

**Live dashboard: [dreamon-green.vercel.app](https://dreamon-green.vercel.app)** ·
[Source](https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON) ·
[Plain-English brief](docs/MENTOR_BRIEF.md) ·
[MCP server](docs/MCP_SERVER.md)

> The hosted copy runs the **same handler and the same engines** as the local server - it is not
> a cut-down build. Open **Saved analyses** and search for **Demo** to see the 74 bundled
> runs (69 habitat, 4 crossing, 1 pipeline). These include repeated runs. The public pipeline
> snapshot omits sequence-level tables and guide charts. New hosted runs live in
> `/tmp` and do not outlive the instance. A function is cut off after a fixed number of
> seconds, so **the first heavy run after the site has been idle can time out on the
> genetic-rescue optimizer or the coupled pipeline - press Run again and it completes.** For an
> unhurried demonstration, run it locally with `python server.py`.

A species reduced to **12 surviving individuals** faces two simultaneous collapse clocks: random mating inside a tiny founder pool erodes heterozygosity and fixes deleterious variants, while a **+2.5 °C** climate shock shrinks and fractures suitable habitat—and even losing a single bridge cell in a landscape can split one connected forest into two isolated fragments.

**DREAMON** connects real comparative genomics, genome-wide CRISPR off-target safety auditing, four-arm diploid population genetics simulation, and climate-stressed spatial habitat & connectivity modeling inside a deterministic, locally runnable workbench. All core scientific calculations run dynamically on supplied inputs with zero hardcoded answers and zero language-model arithmetic.

[**In plain English**](#in-plain-english-start-here) · [**Agency integration (MCP)**](#agency-integration-dreamon-as-an-mcp-server) · [**Team harness**](docs/harness/) · [**Is the data real?**](#is-the-data-real) · [Quick start](#quick-start) · [What the platform covers](#what-the-platform-covers) · [Walk through the demo](#walk-through-the-demo) · [Verified reference results](#verified-reference-results) · [Architecture](#architecture) · [Testing & benchmarking](#testing--benchmarking) · [Privacy & operational safety](#privacy--operational-safety) · [Limitations](#limitations) · [Team contributions](#team-contributions)

---

## Working on this? Start with your harness

Each backend member has one file, with disjoint file ownership so two people cannot
collide in the same hour.

| Who | Harness | Owns | Rubric points |
|---|---|---|---|
| **Everyone, once** | [SHARED-CONTRACT.md](docs/harness/SHARED-CONTRACT.md) | - | the rules the code enforces |
| **Right now** | [NOW-1700.md](docs/harness/NOW-1700.md) | - | the current time-boxed assignment |
| **Member 1** | [Ancient DNA & Genomics](docs/harness/MEMBER-1-ANCIENT-GENOMICS.md) | `features/genomics/`, `data/ancient/` | 30 + share of 15 |
| **Member 2** | [Rewilding Twin](docs/harness/MEMBER-2-REWILDING-TWIN.md) | `features/habitat/`, `features/trophic/` | 20 + share of 15 |
| **Member 3** | [Validation & Stage Test](docs/harness/MEMBER-3-VALIDATION-AND-STAGE.md) | `scripts/`, `run_eval.py`, `EVAL_REPORT.md`, `tests/` | 15, and defends 25 + 20 |
| **UI/UX** | `web/` only | `web/` | 10 |

[docs/harness/README.md](docs/harness/README.md) holds the honest audit against the
printed problem statement: where every rubric row stands, which named datasets are
still missing, and which of the three hard disqualifiers are cleared (all of them).

**Before reading your harness, check you can run the project:**

```bash
python server.py             # serves on 127.0.0.1:8765
python -m pytest -q tests/   # must report 181 passed
```

---

## In plain English (start here)

**DREAMON is a virtual laboratory for saving endangered species.** It reads real DNA and real
map data, and tells a conservation team which small population is about to die out, what is
genetically wrong with it, and which rescue plan actually works.

If you have no biology background, read [`docs/MENTOR_BRIEF.md`](docs/MENTOR_BRIEF.md) - the
whole project explained in ordinary words, with no jargon.

### The problem, without jargon

When a species drops to a few dozen animals, two clocks start ticking at once.

1. **The genetic clock.** A tiny population is forced to breed with close relatives. Harmful
   traits that were rare start doubling up, and the young get weaker each generation. In plain
   words: *the family tree folds in on itself.*
2. **The habitat clock.** The forest is getting hotter and drier and is being cut into
   disconnected islands by roads and farms. A genetically healthy animal still cannot survive
   where there is nowhere left to live.

**These two clocks interact, and almost no tool looks at both.** Geneticists model the DNA,
ecologists model the map, and the animal experiences both at once. DREAMON joins them into one
chain of evidence: read the DNA, find what is broken, check whether a proposed repair is safe,
work out where the animals could still live under a warmer climate, then simulate which rescue
plan leaves the most survivors in 100 years. One click runs the whole chain.

### What you see on screen

Every result is served in three layers, so a non-expert and a reviewer can both use it:

| Layer | What it shows |
|---|---|
| **What this means** | Plain English: what the lab does, why it matters, how to read the result, and a briefing about this specific run |
| **The figures** | Charts and measurements, each with a traceable ID such as `GN-M1` |
| **Evidence** | For every single number: the formula that produced it, the input it came from, and what the software is *not* claiming |

The third layer is the point. **You can click any number and see where it came from.**

### The plain-English layer never invents a number

The dashboard can rewrite any result into conversational English using Gemini, but the model is
not trusted with arithmetic:

- It only ever receives figures that the Python engines have **already computed**, plus the
  explicit list of numbers it is permitted to write.
- Its reply is then **checked against those figures**. If it contains a single number that is
  not in the computed result, the reply is discarded and retried; if it fails again, a briefing
  written offline from the same figures is served instead.
- **With no API key and no network, every laboratory still explains itself.** The offline
  briefing is the default path, not a degraded one.

So the narration layer can change the words. It cannot change the science, and it cannot add a
measurement. Raw DNA sequences are never transmitted to any external service.

---

## Agency integration: DREAMON as an MCP server

A forest or wildlife department can point an MCP-capable AI assistant straight at DREAMON, so
staff ask in ordinary language and **Python answers with the arithmetic**:

```bash
python mcp_server.py        # speaks MCP over stdio, standard library only
```

Nine tools (one per module, plus `explain_run` and `list_runs`) and citable read-only resources
for the contract, the real datasets, the evaluation report and every saved run.

> **The assistant cannot invent a number, because it never computes one.** It chooses what to
> ask; `features/<module>/feature.py` computes, and the reply carries the same
> `dreamon.result.v1` envelope the dashboard renders - metrics, citations, gates with their
> evidence, limitations, and an `inputs_digest` that reproduces the run.

### Two transports, one handler

MCP defines a local transport and a remote one, and DREAMON speaks both from the same
`handle()` function, so they cannot answer differently:

| Transport | How to reach it | Use it for |
|---|---|---|
| **stdio** (recommended) | `python mcp_server.py` | **A department.** Nothing is reachable from the internet; sensitive coordinates never leave the machine. |
| **Streamable HTTP** | `POST` JSON-RPC to [`/mcp`](https://dreamon-green.vercel.app/mcp) | **Reviewers.** Convenient to inspect; `GET /mcp` describes the server in a browser. |

```bash
curl -s https://dreamon-green.vercel.app/mcp                       # describes the server
curl -s -X POST https://dreamon-green.vercel.app/mcp \
     -H 'Content-Type: application/json' \
     -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'            # speaks the protocol
```

> **The hosted endpoint is for inspection, not for deployment.** An MCP server open to the
> internet lets anyone run your compute, which is the opposite of what a wildlife department
> needs. The endpoint says so itself when you GET it.

It imports the module registry, loader and run store **from `server.py` itself** rather than
copying them, so the web dashboard, the CLI evaluator and the MCP server cannot drift apart -
tests in [`tests/test_mcp.py`](tests/test_mcp.py) verify protocol compliance and prove that a run
made over MCP yields the same `inputs_digest` as the same run made directly. The web workbench also
exposes a dedicated **Agency integration → MCP server** sidebar view (`web/index.html`,
`web/app.js`) displaying live `/mcp` tools, copyable benchmark and refusal prompts, client setup
JSON, and a live JSON-RPC protocol console, while `run_eval.py` and the `features/` scientific
engines remain untouched. **No outbound network call** is made for any scientific result, which
matters because endangered-species coordinates are sensitive.

**[docs/MCP_SERVER.md](docs/MCP_SERVER.md)** sets out exactly which data each tool has behind it
today - including the one tool that still runs on synthetic founders - and the ranked list of
datasets that would improve it.

---

## Is the data real?

**Yes, and it is checkable.** Real datasets live in [`real_data/`](real_data/); synthetic
test fixtures live separately in `data/`. The two are never mixed.

### Real DNA - Ensembl

The gene is **TRPV3**, which is involved in how a mammal senses heat - directly relevant to a
species facing a warming climate.

| Animal | Role | Ensembl gene | Verification |
|---|---|---|---|
| **Amur tiger** (*Panthera tigris*) | Endangered - the target | `ENSPTIG00000019488` | protein matches `ENSPTIP00000022856.1` (784 aa) |
| **African lion** (*Panthera leo*) | Vulnerable - close relative + 30,419 bp locus | `ENSPLOG00000009747` | protein matches `ENSPLOP00000013622.1` (791 aa) |
| **Domestic cat** (*Felis catus*) | Healthy reference + 34,454 bp locus | `ENSFCTG00005025000` | protein matches `ENSFCTP00005050538.1` (791 aa) |

> **How we prove it is real.** DNA codes for protein. We translated our assembled coding
> sequence and compared it against the protein Ensembl publishes *separately*. **All three
> matched 100%, zero mismatches.** A single fabricated or mis-assembled letter would have broken
> that check. Full provenance, coordinates and checksums: [`real_data/inputdata.md`](real_data/inputdata.md).
> Both the **Comparative genomics** and **CRISPR safety** panels expose these Ensembl records
> alongside the synthetic planted-truth fixtures as one-click **Dataset** presets (`/api/presets`).

### Real landscape - GBIF, Copernicus, ERA5

A **192-cell grid over the Central India tiger landscape** (Satpura, Melghat, Pench, Kanha,
Tadoba - the forests around Nagpur), at 0.3 degrees (~30 km) spacing:

- **2,117** real *Panthera tigris* occurrence records from **GBIF**
- Real elevation from the **Copernicus DEM**: 180 m to 1,098 m
- Real **ERA5 2023** daily climate: annual mean 21.24 to 27.55 °C, rainfall 791 to 2,045 mm

### What is synthetic, and why that is correct too

`data/` holds synthetic sequences with **deliberately planted errors** - 12 protein-changing
mutations and 11 off-target CRISPR sites. They are not a shortcut; they are the test rig.

- **12 / 12** planted protein-changing mutations recovered
- **11 / 11** planted off-target sites found, at the exact coordinates

**Accuracy cannot be measured on real data, because on real data nobody knows the right
answer.** The synthetic set proves the engine is correct; the real set proves it works on the
real world. Each result states which kind of input it actually ran on - the modules do not
assume.

### Measured on the real data

`python real_data/run_real_tests.py` - **9.63 s** total. Full report:
[`real_data/outputdata.md`](real_data/outputdata.md).

| Comparison | DNA identity | Differences |
|---|---:|---:|
| Tiger vs **lion** (close relative) | **98.386 %** | 38 |
| Tiger vs **domestic cat** (distant relative) | **97.834 %** | 51 |

The tiger came out **more similar to the lion than to the house cat** - biologically correct,
and nothing in the code knows what a lion is. It recovered the relationship from the letters
alone.

On the real 34,454 bp cat locus: **5,595** candidate cut sites located, 8 guides evaluated
(best on-target 0.978), a 4-guide non-clashing set selected, near-match scan in **5.9 ms**.

---

> **Research & decision-support prototype.** Real Ensembl sequences and the real Central India
> grid live in [`real_data/`](real_data/); the cached fixtures in `data/` are deterministic
> synthetic sequences with planted ground truth, used to measure accuracy, and default habitat
> grids use seeded synthetic terrain. Each run reports which kind of input it used. Real-world
> conservation, clinical, or field interventions require surveyed ecological data, specialist
> review, and wet-lab validation.

---

## Quick start

### Prerequisites
- **Python 3.12+** (tested on Python 3.13 / 3.14) with **`numpy`** (`>=2.0`, listed in `requirements.txt`; install `pytest` to run the test suite)
- A modern desktop browser (vanilla ES modules; no Node.js or frontend build step)
- Zero cloud account or API key required for core scientific workflows

### Run on an existing checkout

Open a terminal in the repository root (containing `server.py`) and start the local loopback server:

```bash
python server.py
```

Open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** in your browser. Keep the terminal running during the session and press `Ctrl+C` to stop.

To run the **MCP server** locally over standard input/output (zero external dependencies):

```bash
python mcp_server.py
```

To launch the standalone **Critical Habitat Detector** preview (Tarjan's articulation-point editor):

```bash
python -m features.critical_habitat.preview
```

Open **[http://127.0.0.1:8766/features/critical_habitat/preview.html](http://127.0.0.1:8766/features/critical_habitat/preview.html)**.

### Fresh checkout on Windows (Command Prompt)

```cmd
git clone https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON.git
cd YCCE-HACKKUMBH2026_DREAMON
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install numpy pytest
python server.py
```

> **Environment consistency:** Use the same Python interpreter across dependency installation, `server.py`, `run_eval.py`, and `pytest`.

### Single-command CLI evaluation & benchmarks

```bash
python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42
python scripts/benchmark.py
```

---

## What the platform covers

### Coupled 4-stage SDG-02 rescue pipeline

Each stage consumes the previous stage's measured `handoff` output dynamically rather than hardcoding or re-typing numbers:

```text
Unseen ortholog FASTA pair + surrogate genome FASTA + climate shock (+2.5 °C)
   │
   ▼
[1] genomics     k-mer anchor -> banded Needleman-Wunsch -> 6-frame codon scan
   │             isolates FIXED NONSYNONYMOUS edits from synonymous drift
   │             ──► deleterious_load, candidate loci, healthy donor alleles
   ▼
[2] crispr       PAM scan -> declared-weight on-target score -> pigeonhole k-mer off-target index (0–4 mm)
   │             returns exact coordinates, strand, and per-position mismatch offsets; flags decoy guides
   │             ──► safe multiplex set, rescue_efficiency, offtarget_penalty
   ▼
[3] habitat      Spatial HSI grid baseline vs. +2.5 °C, patch connectivity, ecosystem carbon
   │             ──► k_baseline, k_warmed, thermal_stress
   ▼
[4] population   12 founders, 50–100 generations, paired Monte Carlo replicates across four arms:
                 A  Random mating (mandatory baseline)
                 B  Minimum-kinship optimal founder pairing
                 C  B + CRISPR allele rescue (carrying the off-target fitness cost)
                 D  C under warmed carrying capacity and thermal stress
```

### Module directory & access surface

#### Integrated dashboard sidebar (`web/index.html`, `web/app.js`, `server.py`) & MCP tools (`mcp_server.py`)

| Rail Group | Dashboard View | Module / Handler | MCP Tool | Purpose |
| --- | --- | --- | --- | --- |
| **Maps and tools** | **Habitat map** *(default)* | `features/habitat/` | `simulate_habitat_warming` | Matched baseline vs. climate-stressed spatial suitability, connectivity, ecosystem carbon, and $K$ |
| **Maps and tools** | **Find weak links** | `features/weaklinks/` *(reuses `habitat`)* | `find_habitat_weaklinks` | Identifies single load-bearing cells whose loss splits connected patches, with interactive bridge removal/restoration |
| **Maps and tools** | **Reconnect habitats** | `features/corridors/` *(reuses `habitat`, `weaklinks`)* | `plan_wildlife_corridors` | Plans least-cost corridors above a compatibility floor to join separated patches |
| **Science modules** | **Coupled workbench** | `features/pipeline/` · `run_eval.py` | `run_coupled_rescue_pipeline` | End-to-end execution chaining `genomics` → `crispr` → `habitat` → `population` |
| **Science modules** | **Comparative genomics** | `features/genomics/` | `compare_orthologs` | Ortholog alignment, codon scan, nonsynonymous vs. synonymous filter, with real Ensembl `TRPV3` & synthetic presets |
| **Science modules** | **CRISPR safety** | `features/crispr/` | `audit_crispr_offtargets` | PAM discovery, declared-weight on-target ranking, lossless off-target scan, with real Ensembl locus & synthetic decoy presets |
| **Science modules** | **Genetic-rescue optimizer** | `features/population/` | `optimize_population_rescue` | Four-arm diploid bottleneck recovery vs. random mating with paired seeds |
| **Audit** | **Inspector** | `web/app.js` · `/api/explain` · `/api/ask` · `/api/export/` | `explain_run` · `list_runs` | Re-opens immutable `.runs/*.json` records, generates number-verified briefings, answers grounded questions, exports JSON |
| **Agency integration** | **MCP server** | `mcp_server.py` · `/mcp` · `web/app.js` | All 9 tools + `dreamon://*` resources | Client setup snippet, live `/mcp` tool list, copyable benchmark & refusal prompts, and live JSON-RPC protocol console |

#### Standalone tools & auxiliary endpoints

| Capability | Module | Access surface | Purpose |
| --- | --- | --- | --- |
| **Critical Habitat Detector** | `features/critical_habitat/` | Standalone preview (`python -m features.critical_habitat.preview` on `:8766`) · Python API | $O(V + E)$ Tarjan articulation-point detector with interactive cell blocking & restoration |
| **Corridor Planner** | `features/corridor/` | Python API (`features.corridor.feature.run`) · `tests/corridor/` | Multi-source Dijkstra least-cost corridors + Kruskal MST vs. straight-line baseline |
| **FASTA & Literature Inspector API** | `features/inspector/` | `web/inspector.js` · `/api/inspect`, `/api/copilot`, `/api/evidence`, `/api/species` | Standalone FASTA IUPAC validation, GC% analysis, Europe PMC literature lookup, and print/PDF export support |

---

## Walk through the demo

1. **Compare climate scenarios in Habitat map (`http://127.0.0.1:8765`):** Run once with warming `0 °C` and rainfall `0%` (confirming baseline and stressed maps match), then test `+2.5 °C` (`0%` rainfall) and `+2.5 °C` (`-8%` rainfall) to inspect lost vs. retained suitable area (`HA-C1` / `HA-C2`) alongside both the plain-English **What this means** briefing and the **Show evidence** drawer.
2. **Protect bottlenecks & plan corridors:** Open **Find weak links** to identify and simulate removing the worst bridge cell (and test **Restore it**), then open **Reconnect habitats** to compute least-cost compatible corridors. For interactive Tarjan cell editing on `:8766`, run `python -m features.critical_habitat.preview` and test blocking/restoring row `1`, col `3` (`3 × 7` `bridge` demo).
3. **Run real Ensembl data in Comparative genomics & CRISPR safety:** Choose the built-in **Dataset** presets (such as *Amur tiger vs African lion* or *Domestic cat TRPV3 locus, 34,454 bp*) to execute real Ensembl DNA directly through the same engine path, or switch to the planted-truth synthetic presets to verify exact mutation/off-target recovery.
4. **Run the coupled 4-stage SDG-02 chain:** Open **Coupled workbench**, keep `seed = 20260101` and `+2.5 °C`, and run the full pipeline (`genomics` → `crispr` → `habitat` → `population`) to inspect each stage's measured `handoff` values and four-arm rescue comparison against random mating.
5. **Audit runs & test the MCP protocol live:** Open **Inspector** to question any saved run via deterministic `/api/ask` retrieval and download `.runs/*.json`. Open **Agency integration → MCP server** in the left rail to inspect tools served from `/mcp`, execute live JSON-RPC calls in the protocol console, or copy questions to test a local `python mcp_server.py` connection.

---

## Verified reference results

Full methodology, baseline comparisons, and honest scope disclosures live in **[`EVAL_REPORT.md`](EVAL_REPORT.md)**.

### 1. Core SDG-02 computational & algorithmic benchmarks (`EVAL_REPORT.md`)

| Benchmark / Gate | Measured Result |
| --- | --- |
| **Comparative genomics (`molecular-comparison`)** | **12/12** planted nonsynonymous edits recovered at exact nt coordinates; 35 synonymous changes filtered; 94.57% identity across 1,197 aligned columns |
| **Alignment efficiency (2,400 nt)** | Banded Needleman-Wunsch is **10.3× faster** (14,112.5 ms vs. 145,809.4 ms) with **23.5× lower peak memory** (1,201 KB vs. 28,236 KB) and **byte-identical** alignment |
| **CRISPR off-target audit (`crispr-off-target-audit`)** | **11/11** planted off-target sites recovered at exact coordinates with mismatch offsets; **2/2** decoy guides flagged `HIGH`; pigeonhole k-mer seed index is **65× faster** on scan phase (`4.8 ms` vs. `312.0 ms`) with an identical hit set |
| **Population rescue (`population-genetic-rescue`)** | Optimal founder pairing beats random mating on retained heterozygosity ($H_e$) in **5/5** independent seeds (`42`, `20260101`, `7`, `1234`, `99`); at seed `42`, extinction risk drops **85.0% → 20.0% → 0.0%** (Arms A → B → C) |
| **End-to-end coupled runtime (`seed=42`)** | ~9.2 s across all four stages via `run_eval.py` |

### 2. Climate comparison reference (`features/habitat/`, seed `20260101`, 24 × 32 grid, 2 km cells, threshold `0.5`)

| Temperature change | Rainfall change | Suitable area | Change from baseline | Effective $K$ |
| ---: | ---: | ---: | ---: | ---: |
| `0 °C` | `0%` | `2,480 km²` | `0 km²` | `122` |
| `+2.5 °C` | `0%` | `2,164 km²` | `−316 km²` | `107` |
| `+2.5 °C` | `−8%` | `1,872 km²` | `−608 km²` | `93` |

**Arithmetic verification:** Each grid cell covers $2 \times 2 = 4\text{ km}^2$. Under `+2.5 °C` and `−8%` precipitation, suitable cells drop from `620` to `468` (`−152` cells = `−608 km²`, or **−24.5%**), while the `57` unsurveyed (`null`) cells remain excluded from both totals. Keeping rainfall at `0%` isolates the temperature-only effect (`−316 km²`).

### 3. Single-bridge connectivity reference (`features/critical_habitat/`, `bridge` demo)

| State | Suitable cells | Connected regions | Largest region | Critical cells |
| --- | ---: | ---: | ---: | ---: |
| Original | `19` | `1` | `19` | `3` |
| Middle bridge blocked (`[1, 3]`) | `18` | `2` | `9` | `0` |
| Middle bridge restored | `19` | `1` | `19` | `3` |

Removing one bridge cell cuts the largest connected region roughly in half (`19 → 9`) while losing only 1 of 19 cells (`5.26%`), illustrating why area and graph connectivity must be evaluated together.

### 4. Real Ensembl & Central India GBIF/ERA5 validation (`real_data/`)

To validate DREAMON on real public datasets independently of the synthetic fixtures in `data/`, `real_data/` caches verified Ensembl `TRPV3` orthologs (*Panthera tigris altaica* `PanTig1.0`, *Panthera leo* `PanLeo1.0`, *Felis catus* `F.catus_Fca126_mat1.0`), a `34,454 bp` genomic locus, and a `12 × 16` (`192`-cell) Central India *Panthera tigris* landscape built from GBIF (`2,117` occurrences in `20.0–23.5° N, 77.0–81.5° E`), Copernicus DEM elevation, and Open-Meteo ERA5 2023 daily climate archive data:

- **Comparative genomics:** Tiger vs. Lion (`98.386%` identity, `38` SNPs) scores closer than Tiger vs. Cat (`97.834%` identity, `51` SNPs), matching true felid phylogeny.
- **Coupled 4-stage pipeline (`seed = 42`):** Scans `5,595` NGG PAMs across the real `34,454 bp` Cat `TRPV3` locus (`5.9 ms` scan), lowers random-mating extinction risk from `100.0% → 0.0%` (`He = 0.7517`), and finishes end-to-end in `4.86 s`.
- **Central India connectivity & corridors:** Baseline suitability covers `104/192` cells with `12` articulation bridges (`1.68 ms`) and `2` Kruskal MST corridors (`1,800 km²`, connectivity `0.8173 → 0.9811`, `64.1%` resistance savings vs. straight-line paths); under `+2.5 °C` & `−8%` rainfall, suitable cells fall to `29/192` (`−72.1%`).

Full source metadata and outputs: **[`real_data/inputdata.md`](real_data/inputdata.md)** and **[`real_data/outputdata.md`](real_data/outputdata.md)**.

### Reading map states & metrics accurately
- **Suitable:** Meets the modeled climate/threshold criteria; does not prove field occupancy.
- **Unknown (`"unknown"` / `null`):** Insufficient survey data; rendered hatched, excluded from habitat loss totals, and treated as a non-routable barrier in connectivity and corridor planners.
- **Connected / Proposed corridor:** Connected under 4-neighbor (or 8-neighbor in `corridor`) grid adjacency and declared resistance assumptions; real animal movement, land tenure, and community consent require field verification.
- **Effective $K$:** Modeled capacity scaled by habitat connectivity; not a measured population census.

---

## Architecture

DREAMON cleanly separates scientific computation (`features/*/feature.py`), shared integrity, sequence, and guarded narration primitives (`shared/`), local/serverless HTTP & MCP routing (`server.py`, `mcp_server.py`, `api/index.py`), and a zero-build ES-module SVG/Canvas frontend (`web/` + `features/*/panel.js`). Both **vertical layering** (Dashboard / MCP Clients / CLI -> Server, Contract & Narration -> Compute Engines -> Data & Verification) and **horizontal coupling** (`genomics` -> `crispr` -> `habitat` -> `population`) are shown below:

```mermaid
flowchart TB
    subgraph L1["1. Presentation, Assistant and CLI Entry Layer"]
        direction LR
        UI_WB["Dashboard Shell and Live MCP Console (web/index.html, web/app.js)"]
        MCP_CLI["Local AI Assistants (stdio JSON-RPC via python mcp_server.py)"]
        UI_CH["Tarjan Bridge Preview (features/critical_habitat/preview.html :8766)"]
        CLI["CLI Evaluators (run_eval.py, real_data/run_real_tests.py)"]
    end

    subgraph L2["2. Routing, Protocol, Narration and Provenance Layer"]
        direction LR
        SRV["HTTP and /mcp Server (server.py :8765, Vercel api/index.py)"]
        MCP_SRV["MCP Handler (mcp_server.py: 9 Tools and dreamon:// Resources)"]
        NAR["Guarded Plain-English Layer (shared/narrate.py, verify_numbers)"]
        ENV["Envelope, Evidence Gates and Store (shared/envelope.py, .runs/ or /tmp)"]
    end

    subgraph L3["3. Coupled 4-Stage SDG-02 Rescue Core (features/pipeline/)"]
        direction LR
        GEN["Stage 1: Comparative Genomics (k-mer + Banded NW + 6-Frame ORF)"]
        CRI["Stage 2: Multiplex CRISPR Safety (NGG PAM + Pigeonhole Off-Target Scan)"]
        HAB["Stage 3: Ecological Digital Twin (HSI Grid +2.5 C + Carbon + K)"]
        POP["Stage 4: Population Optimizer (12 Founders, 4 Paired Arms vs Random)"]
        GEN -- "deleterious_load, donor alleles" --> CRI
        CRI -- "rescue_efficiency, offtarget_penalty" --> HAB
        HAB -- "k_baseline, k_warmed, thermal_stress" --> POP
    end

    subgraph L4["4. Spatial Conservation and Sequence Inspector Engines"]
        direction LR
        WL["Dashboard Weak Links and Corridors (features/weaklinks/, features/corridors/)"]
        CH["Critical Habitat Detector (features/critical_habitat/, Tarjan O(V+E))"]
        COR["Corridor Planner (features/corridor/, Multi-Source Dijkstra + Kruskal MST)"]
        INSP["Inspector API and Literature Search (features/inspector/, web/inspector.js)"]
    end

    subgraph L5["5. Offline Datasets, Verification and Optional External APIs"]
        direction LR
        SYN["Synthetic Planted-Truth Fixtures (data/)"]
        REAL["Real Ensembl TRPV3 + GBIF/ERA5/DEM Bundle (real_data/)"]
        TST["Pytest Suite, Presets and MCP Parity Checks (tests/, EVAL_REPORT.md)"]
        EXT["Opt-In Only: Gemini Rewrite (/api/explain, /api/copilot) & Europe PMC"]
    end

    UI_WB --> SRV
    MCP_CLI --> MCP_SRV
    MCP_SRV --> SRV
    UI_CH --> CH
    CLI --> L3
    CLI --> L4

    SRV --> ENV
    SRV --> NAR
    SRV --> GEN
    SRV --> WL
    SRV --> INSP
    MCP_SRV --> NAR
    MCP_SRV --> ENV

    HAB -. "HSI grid & threshold" .-> WL
    HAB -. "HSI grid & threshold" .-> CH
    HAB -. "Warmed suitability & elevation" .-> COR

    L3 --> SYN
    L3 --> REAL
    L4 --> REAL
    L3 --> TST
    L4 --> TST
    NAR -. "Opt-in numbers checked" .-> EXT
    INSP -. "Opt-in only" .-> EXT
```

### Repository layout

| Path | Responsibility |
| --- | --- |
| `server.py` | `ThreadingHTTPServer`, static serving (`web/`, `features/`, `data/`, `real_data/`), `/api/features`, `/api/presets`, `/api/labguide`, `/api/run`, `/api/runs`, `/api/explain`, `/api/ask`, `/api/export/`, `GET/POST /mcp`, plus `/api/inspect`, `/api/copilot`, `/api/evidence`, `/api/species` |
| `mcp_server.py` | Zero-dependency JSON-RPC 2.0 MCP server (`stdio` + shared `handle()` for `/mcp`) exposing 9 tools and `dreamon://*` provenance/run resources |
| `api/index.py` & `vercel.json` | Serverless entry point (`dreamon-green.vercel.app`) wrapping the identical `Handler` with `/tmp` / in-memory fallback and 60 s `maxDuration` |
| `run_eval.py` | Single-command offline CLI evaluator reproducing coupled pipeline metrics |
| `shared/envelope.py` | `dreamon.result.v1` envelope (`v2` contract), SHA-256 `inputs_digest`, evidence-enforced gates |
| `shared/bio.py` | FASTA validation, 6-frame translation/ORF scan, k-mer index, naive & banded Needleman-Wunsch |
| `shared/narrate.py` | Plain-English lab guides (`LAB_GUIDE`), deterministic offline briefings, and digit-checked optional Gemini narration (`verify_numbers`) |
| `features/pipeline/` | Coupled four-stage orchestrator |
| `features/genomics/` | Cross-species ortholog alignment and coding vs. drift variant classifier |
| `features/crispr/` | PAM scanning, declared-weight on-target scoring, lossless k-mer off-target index |
| `features/population/` | Four-arm diploid bottleneck simulator & Wright-Fisher verification |
| `features/habitat/` | Spatial HSI grid, `+2.5 °C` perturbation, fragmentation, ecosystem carbon, and $K$ |
| `features/weaklinks/` & `features/corridors/` | Dashboard bridge-cell detector and compatibility-floored corridor planner reusing `features/habitat/` |
| `features/corridor/` | Multi-source Dijkstra least-cost corridors and Kruskal MST ([details](docs/corridor/EXPLAIN.md)) |
| `features/critical_habitat/` | Linear-time Tarjan articulation-point detector & interactive `:8766` preview ([details](docs/critical_habitat/EXPLAIN.md)) |
| `features/inspector/` | FASTA IUPAC inspector, copilot, Europe PMC evidence, species catalogue, print/PDF export ([details](docs/inspector/EXPLAIN.md)) |
| `real_data/` | Real Ensembl (`PanTig1.0`, `PanLeo1.0`, `F.catus_Fca126_mat1.0` `TRPV3`), GBIF *Panthera tigris*, Open-Meteo DEM/ERA5 climate datasets, `inputdata.md`, `outputdata.md`, and `run_real_tests.py` |
| `web/` & `web/shared/` | Sidebar workbench shell (`index.html`, `app.js`), light/dark CSS tokens, MCP live console, reusable table/chart helpers, SVG/biovis renderers |
| `data/`, `scripts/`, `tests/`, `docs/` | Planted offline fixtures, benchmark/fixture generators, pytest suites (`test_mcp.py`, `test_presets.py`, `test_habitat_tools.py`, `test_real_data.py`, etc.), and guides (`MCP_SERVER.md`, `MENTOR_BRIEF.md`) |

### Engineering rationale
- **Offline-first local Python server:** Guarantees cold-start reproducibility during live stage demos without venue Wi-Fi or cloud dependencies.
- **Zero-build vanilla ES modules + SVG/Canvas:** Eliminates bundler drift across contributor machines and keeps every visual directly inspectable.
- **Immutable runs & evidence enforcement:** Every saved run in `.runs/` stores its `inputs_digest`, `seed`, and source citations; `shared/envelope.py` rejects any `met` gate lacking an `evidence` string.
- **Algorithmic rigor over brute force:** Banded DP alignment (`O(n·band)`), lossless pigeonhole k-mer off-target indexing, Tarjan biconnectivity (`O(V + E)`), and Dijkstra/Kruskal routing are benchmarked against naive baselines rather than approximated by an LLM.

---

## Testing & benchmarking

Run tests from a second terminal using the same Python interpreter (**198 passed** across the full `python -m pytest -q` suite). **If a server is already running on port `8765`, stop it before running HTTP integration tests** (otherwise tests probing `:8765` will hit the existing process instead of the test fixture), then restart `server.py` afterward.

```bash
python -m pytest -q
python -m pytest -q tests/test_mcp.py tests/test_presets.py tests/test_habitat_tools.py tests/critical_habitat tests/corridor tests/test_inspector.py tests/test_real_data.py
python real_data/run_real_tests.py
python -m tests.critical_habitat.benchmark
python scripts/benchmark.py
```

See [`real_data/inputdata.md`](real_data/inputdata.md) and [`real_data/outputdata.md`](real_data/outputdata.md) for the real Ensembl (`TRPV3` Tiger/Lion/Cat) and Central India *Panthera tigris* GBIF/ERA5/DEM validation inputs and measured results.

| Test coverage area | Verified behaviors |
| --- | --- |
| **Contract & reproducibility** | Schema integrity, SHA-256 `inputs_digest` repeatability across runs, non-empty metric citations, and gate evidence enforcement |
| **MCP protocol & HTTP/stdio parity (`tests/test_mcp.py`)** | JSON-RPC handshake, malformed line recovery, unknown-method handling, 9-tool registry parity with `server.py`, identical `inputs_digest` vs. direct calls, `dreamon://*` resources, and `/mcp` HTTP delegation |
| **Dataset presets (`tests/test_presets.py`)** | Verifies every preset points to an existing FASTA file, refuses missing form fields loudly, and labels synthetic defaults explicitly |
| **Comparative genomics** | Naive vs. banded alignment byte-identity, speedup scaling, and 12/12 planted nonsynonymous recovery |
| **CRISPR off-target safety** | Lossless k-mer index parity vs. exhaustive scan, exact coordinate/mismatch detection on planted decoys |
| **Population rescue** | Paired-seed dominance of optimal pairing over random mating (`5/5` seeds) and realised-$N_e$ Wright-Fisher sanity checks |
| **Habitat, weak links & connectivity** | Zero-change parity, unsurveyed (`null`/`"unknown"`) preservation, bridge removal/restoration (`weaklinks`, `corridors`), exhaustive 512-map `3 × 3` Tarjan vs. BFS parity, unreachable barrier handling |
| **Inspector & export** | IUPAC FASTA validation, offline copilot fallback without keys, sequence sanitization before external AI calls, and export asset checks |

See [`EVAL_REPORT.md`](EVAL_REPORT.md) and [`docs/DECISIONS.md`](docs/DECISIONS.md) for measured runs, environment specs, and trade-offs.

---

## Privacy & operational safety

- **Keep sensitive data out of Git:** Use the provided synthetic examples for public demos; never commit private wildlife coordinates, restricted genomic datasets, or personal credentials.
- **Review `.runs/` before sharing:** Saved runs in `.runs/` persist full input payloads and results locally (ignored via `.gitignore`).
- **Optional external services & guarded narration:** Core workbench calculations (`pipeline`, `genomics`, `crispr`, `population`, `habitat`, `weaklinks`, `corridors`, `critical_habitat`, `corridor`, `run_eval.py`, and stdio `mcp_server.py`) make **zero network calls**. When `GEMINI_API_KEY` is configured in `.env`, `POST /api/explain` (via `shared/narrate.py`) optionally rewrites computed figures into prose and verifies every digit against the computed envelope before returning it—automatically falling back to the deterministic offline briefing otherwise. Similarly, `POST /api/copilot` strips raw sequences via `sanitize_context_for_ai()` and `GET /api/evidence` optionally queries Europe PMC; both fall back cleanly offline.
- **Local stdio vs. hosted `/mcp`:** Deploy `python mcp_server.py` (stdio) inside an organization so sensitive species coordinates and runs never leave the machine. The hosted `/mcp` HTTP endpoint on Vercel has no authentication and is provided strictly for protocol inspection.
- **Secret hygiene:** Copy [`.env.example`](.env.example) to `.env` locally for optional keys; never commit `.env` or hardcode keys in client JS.
- **Startup troubleshooting:** Ensure your working directory contains `server.py`, your target virtual environment (`numpy`) is active, and port `8765` (or `8766` for `critical_habitat` preview) is free.

---

## Limitations

- **Synthetic cached benchmarks & synthetic population founders:** `data/` contains deterministic synthetic sequences with planted truth and generated terrain so recovery claims are mathematically auditable. While `real_data/` provides real Ensembl `TRPV3` DNA and a real Central India GBIF/ERA5/DEM landscape, `optimize_population_rescue` (`features/population/`) still uses synthetic 12-animal founder populations rather than confidential zoo studbooks or SNP panels.
- **Declared-weight CRISPR & functional habitat models:** CRISPR on-target and specificity models transparently reimplement the published *form* of position/sequence scoring with declared weights rather than experimental Doench Rule Set 2 or CFD lookup matrices; no guide should enter wet-lab use on these scores alone. Similarly, the habitat HSI curve is a declared functional response not yet empirically fitted against multi-year GBIF range-contraction time series.
- **Population & scale bounds:** Default inbreeding depression (`0.5` lethal equivalents) and 30–60 kb scanned loci are simplified planning models; full vertebrate genomes carry orders of magnitude more potential off-target sites.
- **Static spatial grids:** Habitat, weak-link, critical-habitat, and corridor grids evaluate static 4-/8-neighbor snapshots without modeling seasonal migration, land ownership, road mitigation costs, or species-specific dispersal behavior.

---

## Team contributions

| Workstream | Contributor | Record |
| --- | --- | --- |
| Core 4-stage workbench (`pipeline`, `genomics`, `crispr`, `population`, `habitat`), server, evaluation harness & benchmarks | Atharv Chaskar | [Main commit history](https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON/commits/main/) |
| Least-cost wildlife corridor & connectivity planner (`features/corridor/`) | prathamesh | [PR #1](https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON/pull/1) |
| Genomic inspector, scientific copilot, Europe PMC evidence & PDF export (`features/inspector/`) | Vedarth Joshi | [PR #2](https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON/pull/2) |
| Interactive critical habitat detector via Tarjan's algorithm (`features/critical_habitat/`) | NickXBT | [PR #3](https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON/pull/3) |

---

## Additional documentation

- [`CODEBASE_EXPLAINED.md`](CODEBASE_EXPLAINED.md) — **Start here to read the code.** What every file does, how each calculation works, and where every number comes from
- [`docs/MENTOR_BRIEF.md`](docs/MENTOR_BRIEF.md) — Plain-English project overview, real-data proof, and current status
- [`docs/MCP_SERVER.md`](docs/MCP_SERVER.md) — MCP architecture, tool/resource catalogue, data honesty table, and ranked data roadmap
- [`EVAL_REPORT.md`](EVAL_REPORT.md) — One-page quantitative evaluation, baselines, and gap audit
- [`real_data/inputdata.md`](real_data/inputdata.md) · [`real_data/outputdata.md`](real_data/outputdata.md) — Real Ensembl & Central India GBIF/ERA5/DEM dataset provenance and measured outputs
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — Architecture & modeling trade-offs
- [`docs/ARCHITECTURE_V2.md`](docs/ARCHITECTURE_V2.md) — Coupled SDG-02 system blueprint
- [`docs/dreamon/harness/CONTRACT.md`](docs/dreamon/harness/CONTRACT.md) — Module request/result envelope contract
- [`TEAMMATES.md`](TEAMMATES.md) · [`docs/TEAM_GUIDE.md`](docs/TEAM_GUIDE.md) — Teammate onboarding & conflict-free workflow
- [`docs/corridor/EXPLAIN.md`](docs/corridor/EXPLAIN.md) · [`docs/critical_habitat/EXPLAIN.md`](docs/critical_habitat/EXPLAIN.md) · [`docs/inspector/EXPLAIN.md`](docs/inspector/EXPLAIN.md) — Feature deep-dives
