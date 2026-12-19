# DREAMON — the codebase explained

**Who this is for:** a teammate or a reviewer who has never opened this repository and
wants to know *what each file does*, *where every number comes from*, and *which line
computes it*. No prior knowledge of the project is assumed. Biology terms are defined in
[`docs/BIOLOGY_GLOSSARY.md`](docs/BIOLOGY_GLOSSARY.md).

Read sections 1–3 and you can follow any run end to end. The rest is reference.

---

## 1. The 60-second model

DREAMON is a **local HTTP server plus a set of pure-Python compute engines**. There is no
framework, no database, no build step and no model training.

```
browser  ──HTTP──▶  server.py  ──▶  features/<name>/feature.py : run(payload)
                        │                          │
                        │                          ▼
                        │                   returns a plain dict
                        ▼                          │
                 shared/envelope.py  ◀─────────────┘
                 wraps it, stamps a SHA-256 of the INPUTS, saves it
                        │
                        ▼
                  .runs/<run_id>.json   (immutable)
```

Three rules hold everywhere, and most of the code exists to enforce them:

1. **Every number is computed from the payload at request time.** Nothing is looked up
   from a table of answers.
2. **A run is identified by a digest of its inputs**, so the same inputs always give the
   same numbers.
3. **"Unknown" is a real value, never silently 0.** A cell that was never surveyed is
   excluded from totals; a claim without evidence cannot pass a gate.

---

## 2. One run, end to end

Follow a **Compare DNA** click. Line numbers are current at the time of writing; the
function names are the stable part.

| # | Where | What happens |
|---|---|---|
| 1 | `web/app.js` | collects the form into `{feature, seed, payload}` and `POST`s `/api/run` |
| 2 | `server.py` → `Handler.do_POST` | parses JSON, validates the feature name |
| 3 | `server.py` → `load_feature(fid)` | `importlib.import_module("features.genomics.feature")`, then **reloads** it so edits appear without restarting |
| 4 | `features/genomics/feature.py` → `run(payload)` | does the actual science and returns a dict of `metrics`, `tables`, `gates`, `citations` |
| 5 | `shared/envelope.py` → `wrap(...)` | adds `run_id`, `inputs_digest`, timings; **validates the gates** |
| 6 | `server.py` → `RunStore.save` | writes `.runs/<run_id>.json` once, never mutated |
| 7 | `web/app.js` + `features/genomics/panel.js` | renders metrics, tables and SVG charts |

**The payload is the only input.** If you change a field in the form, step 5 produces a
different `inputs_digest`, which is how you can prove a number was recomputed and not
replayed.

### Why `importlib.reload` is there

`load_feature` reloads the module on every call. That is deliberate: during the build a
teammate could edit `features/habitat/feature.py` and refresh the browser without
restarting the server. It costs a few milliseconds per request and is safe because
feature modules hold no mutable global state.

---

## 3. The contract every module obeys

This is the part to understand before changing anything. It lives in
**`shared/envelope.py`** (118 lines).

### 3.1 The envelope

`wrap(feature, seed, payload, body, duration_ms)` returns:

```jsonc
{
  "contract": "dreamon.result.v1",
  "run_id":   "genomics-20261219T003823Z-691cf0",
  "feature":  "genomics",
  "seed":     20260101,
  "inputs_digest": "sha256:2cba19bfcd…",
  "headline": "94.57% identity over 1197 aligned columns…",
  "metrics":  [ {"id": "GN-M1", "label": "Sequence identity", "value": 94.57, …} ],
  "tables":   [ … ],
  "gates":    [ {"id": "molecular-comparison", "state": "met", "evidence": "…"} ],
  "citations":[ … ],
  "duration_ms": 382
}
```

### 3.2 `inputs_digest` — why it is over the inputs only

```python
def digest(obj) -> str:                 # shared/envelope.py
    return "sha256:" + hashlib.sha256(canonical(obj).encode()).hexdigest()
```

It is computed over `{feature, seed, payload}` — **never over the output**. That matters:
if it covered the output, adding a new metric would change the digest and two runs that
used identical inputs would look different. Because it covers inputs only, you can hand a
judge a digest and they can reproduce it.

`canonical()` is `json.dumps(obj, sort_keys=True, separators=(",", ":"))`, so key order
cannot change the hash.

### 3.3 Gates must carry evidence

```python
def validate_gates(gates):              # shared/envelope.py
    # a gate claiming "met" without an evidence string raises
```

A module cannot claim success by asserting it. This is what makes the system refuse to
flatter itself — see the live example in §9.

### 3.4 Volatile fields

Timings are marked `"volatile": True`. Reproducibility checks skip them, because wall
time legitimately differs between machines.

---

## 4. Directory map

| Path | What lives here |
|---|---|
| `server.py` | the whole HTTP layer: routing, static files, the run store, Ask DREAMON |
| `mcp_server.py` | the same engines exposed as 11 MCP tools over stdio JSON-RPC 2.0 |
| `api/index.py` | the Vercel serverless entry point; delegates to the same handler |
| `run_eval.py` | the command that rebuilds `EVAL_REPORT.md` |
| `shared/` | seven primitives every feature imports |
| `features/<name>/feature.py` | one compute engine, one `run(payload)` function |
| `features/<name>/panel.js` | that engine's form and result rendering, loaded on demand |
| `web/` | dashboard shell, charts, styling — plain ES modules, zero build |
| `field/` | the installable offline field app (PWA) in English, Marathi and Hindi |
| `data/` | synthetic fixtures with **planted ground truth** — the scoring rig |
| `real_data/` | real Ensembl / NCBI / GBIF / ERA5 data — no ground truth to score against |
| `tests/` | 30 test files, 482 checks |
| `scripts/` | benchmarks and the two external cross-checks |
| `docs/` | glossary, harnesses, MCP guide |

---

## 5. `shared/` — the seven primitives

### `shared/bio.py` (301 lines) — sequence mathematics

Everything genomic bottoms out here.

| Function | What it does |
|---|---|
| `parse_fasta(text, max_records=50)` | strict FASTA reader; rejects rare IUPAC codes (`B D H K M R S V W Y`), accepts `N` |
| `revcomp(s)` | reverse complement via `str.translate` |
| `genetic_code(name)` / `GENETIC_CODES` | standard table **and** the vertebrate mitochondrial table (NCBI table 2: `TGA`=Trp, `ATA`=Met, `AGA`/`AGG`=stop) |
| `translate(seq, frame, code)` | codon → amino acid |
| `longest_orf(seq, code)` | searches all six frames for the longest open reading frame |
| `kmer_index(seq, k)` | k-mer → positions |
| `minimizer_anchors(a, b, k=12, cap)` | shared k-mers → candidate diagonals |
| `naive_nw(a, b)` | full O(n·m) Needleman–Wunsch — the **reference** implementation |
| `banded_nw(a, b, band=64, anchor_diag=0)` | the fast path: only a band around the anchor diagonal |
| `transition(x, y)` | is a substitution a transition (A↔G, C↔T) or a transversion? |

**The speed claim.** `banded_nw` is 10.3× faster than `naive_nw` with 23.5× less peak
memory on a 2,400 nt pair, and returns a **byte-identical** alignment. Both are kept in
the repo precisely so the fast one can be checked against the slow one
(`tests/test_genomics.py`).

> **Why the mitochondrial table matters.** This was a real bug. `longest_orf` originally
> used the nuclear table for everything, so mitochondrial genes hit 11 false stop codons
> and the nonsynonymous/synonymous ratio came out at **12.2** — backwards for CYTB, a
> gene under strong purifying selection. The fix was to choose the genetic code *before*
> the frame search (`features/genomics/feature.py::_pick_genetic_code`, which counts
> in-frame stops under each table and picks the better one). The ratio became **0.223**.

### `shared/envelope.py` (118) — the contract
See §3.

### `shared/decision.py` (176) — published thresholds

Turns a number into a verdict, with the source attached. Each threshold carries `source`
and `why`:

| Threshold | Value | Source |
|---|---|---|
| `ne_short_term` | 50 | Franklin's 50/500 rule |
| `ne_long_term` | 500 | Franklin's 50/500 rule |
| `inbreeding_f` | 0.125 | |
| `he_retention` | 0.90 | |
| `guide_min_mismatch` | 3 | |
| `guide_specificity` | 0.80 | |

`verdict()` returns `ACCEPTABLE` / `MARGINAL` / `FAILS` / `unknown`, with a 10 % margin
band. **`unknown` never passes.**

### `shared/eligibility.py` (68) — inclusive and exclusive parameters

This is the module that answers "what did you filter out, and did you decide that before
or after seeing the answer?"

```python
crit = Criteria()
crit.include("GN-nonsyn", rule="codon changes the amino acid", reason="…")
crit.exclude("GN-syn", rule="silent codon change", reason="…", unit="codons")
# … run the analysis …
crit.record("GN-syn", removed=35)
report = crit.report()        # {"included": [...], "excluded": [...]}
```

The class **locks** after the first `record()` call, so a criterion cannot be declared
after counts exist. That is what makes the on-screen line *"Declared before the run, not
chosen after seeing the answer"* true rather than a slogan.

### `shared/provenance.py` (159) — where a figure came from

`trail(result, metric_id)` returns five fields for any metric on screen:
`came_from`, `computed_by`, `filtered_out`, `does_not_claim`, `reproduce`.
Asking for an unknown metric raises, naming what *is* available, so a dangling citation
is reported as a module defect rather than rendering blank.

### `shared/sensitivity.py` (172) — how far does the answer move?

One-at-a-time sweeps: `sweep()`, `tornado_chart()`, `table()`, `summarise()`. It carries
an explicit `LIMITATION` constant stating that one-at-a-time sweeps do not capture
interactions between parameters.

Findings it produced: in the population model **growth rate dominates**; in the habitat
model **rainfall matters more than temperature**.

### `shared/narrate.py` (490) — plain English that cannot lie

Optional Gemini rewrite of a result into plain language, wrapped in a hard guard:

1. collect every number present in the computed result;
2. send the result to the model and get prose back;
3. **extract every number from the prose**; if any number is not in the result, reject
   the output and retry once;
4. if it fails again, fall back to a deterministic offline briefing.

The model may rephrase. It may not introduce a figure. If no API key is set, step 4 runs
and the product still works — this is why the demo needs no network.

---

## 6. `features/` — the engines and their mathematics

Each folder has exactly one `run(payload)` entry point.

### 6.1 `features/genomics/` — comparative genomics (539 lines)

**Question:** which differences between two versions of a gene actually change the
protein?

Pipeline inside `run()`:

1. `_load()` reads surrogate and target FASTA (uploaded, or the cached fixture).
2. `_pick_genetic_code()` counts in-frame stop codons under each genetic code and picks
   the one that fits — **before** the ORF search.
3. `minimizer_anchors()` finds the dominant diagonal, then `banded_nw()` aligns.
4. Each aligned column is classified: identical / transition / transversion / indel.
5. Codons are translated under the chosen code; a change is **nonsynonymous** if the
   amino acid differs, **synonymous** if it does not.
6. `tiering.py` grades the evidence.
7. `ancient.py` profiles post-mortem damage (C→T at 5′, G→A at 3′) for ancient samples.

**`tiering.py`** assigns evidence codes `PROT / CHEM / CONS / STOP / FRAME / SILENT / LIT`
and tiers `STRONG / MODERATE / UNCERTAIN / LIKELY_NEUTRAL`. Its docstring states the line
it will not cross:

> SEQUENCE ALONE CANNOT PREDICT AN ORGANISM'S TRAITS.

So it grades *evidence that a difference matters*; it never predicts a phenotype.

**`features/constraint/scorer.py`** is a Zoonomia-*style* constraint score computed from
the three real felid TRPV3 orthologs held locally. It is honest about its reach: for a
synthetic sequence or a marsupial it has no reference, so it returns `unknown` rather
than a number. That is why a thylacine comparison shows `unknown` in the conservation
column — correct behaviour, and the reason nobody should "fix" it by filling zeros.

### 6.2 `features/crispr/` — guide safety audit (637 lines)

**Question:** if we edit this gene, where else in the genome might the scissors cut?

| Function | Mathematics |
|---|---|
| `find_pam_sites(seq, pam)` | scans both strands for the `NGG` protospacer-adjacent motif |
| `on_target_score(proto, pam)` | **Doench-STYLE**, declared weights: `0.30·GC + 0.20·PAM-proximal base + 0.20·seed GC + 0.20·homopolymer + 0.10·PAM`, times a poly-T penalty. Returns the full feature breakdown so a reviewer can audit each term |
| `mismatch_offsets(a, b)` | 0-based positions where guide and site differ |
| `mit_hit_score(offsets)` | **MIT-STYLE**: product of `(1 − weight[i])`, times a spread term, times `1/n²` |
| `cfd_style_score(offsets, guide, site)` | **CFD-STYLE**: per-position tolerance `0.85 − 0.75·(i/19)`, so PAM-proximal mismatches cost far more |
| `build_seed_index(sites, blocks)` + `scan_offtargets(...)` | the **pigeonhole** index |

**The pigeonhole argument.** Split each 20 nt guide into `b` blocks. A site with at most
`b − 1` mismatches must match at least one block exactly. Index the blocks, look up only
the candidates that share a block, and you cannot miss a hit within that bound. Measured:
**65× faster** than exhaustive scan on the same input, returning a **provably identical
hit set**.

> The word **STYLE** in those function names is load-bearing. These restate the published
> *form* of Doench Rule Set 2 and CFD with every weight visible; they are **not** the
> fitted models. Rule Set 2 is a gradient-boosted regression over thousands of features
> trained on measured cutting in one cell line, and it cannot be refitted from the paper.
> No guide should enter a wet lab on these scores alone. This is stated in
> `EVAL_REPORT.md` §9.4 and in the on-screen result.

### 6.3 `features/habitat/` — the ecological digital twin (588 lines)

**Question:** how much suitable habitat survives +2.5 °C, and where does the map break?

```python
def _suitability(cell, cfg, warming, precip_scale):
    if not cell["surveyed"] or cell["precip"] in (None, "unknown"):
        return None                       # ← unknown, NOT zero
    t = _temp(cell, cfg, warming)
    z = (t - cfg["temp_opt_c"]) / cfg["temp_tolerance_c"]
    thermal = math.exp(-0.5 * z * z)      # Gaussian thermal response
    p = cell["precip"] * precip_scale
    water = 0.0 if p < cfg["precip_min_mm"] else min(
        1.0, (p - cfg["precip_min_mm"]) / max(1.0, cfg["precip_min_mm"]))
    return round(thermal * (0.35 + 0.65 * water), 4)
```

- **Thermal term:** a Gaussian centred on the species optimum, so both too cold and too
  hot reduce suitability.
- **Water term:** saturating, with a hard floor at the stated minimum rainfall.
- **`None` means never surveyed.** Those cells are excluded from every total. In the
  reference landscape there are exactly **57** of them, and `HA-M5` reports that count,
  so the exclusion is visible rather than hidden.
- `_temp()` applies an elevation lapse rate before the scenario's warming offset.

`_patches()` and `_edge_cells()` do connected-component labelling under 4-neighbour
adjacency, which feeds fragmentation metrics.

`climate.py` reads paired Central India climate inputs offline by grid ID;
`conservation.py` reads IUCN Red List status from `data/iucn/status.json`, deliberately
kept **separate from scoring** so a Red List category can never leak into a suitability
number.

**Reference result:** 2,480 km² baseline → 1,872 km² at +2.5 °C and −8 % rainfall, a loss
of **608 km²** (−24.5 %), with 620 → 468 of 711 scored cells.

### 6.4 `features/trophic/` — food chain and carbon (123 lines)

```python
def miami_npp(temp_c, precip_mm):
    """Lieth (1975), g dry matter / m² / year."""
    return min(3000 / (1 + math.exp(1.315 - 0.119 * temp_c)),
               -3000 * math.expm1(-0.000664 * precip_mm))
```

The **Miami model**: net primary production is the *minimum* of a temperature-limited and
a rainfall-limited curve — growth is capped by whichever is scarcer. `production()` then
applies a 10 % trophic transfer efficiency per level.

> **Honest result:** the trophic ratio comes out at **0.9575, below 1**. Plant production
> falls faster than area (24.96 % vs 23.1 %), but prey-limited capacity falls slightly
> *slower*, because the cells lost are the low-productivity ones. **This must not be
> described as amplification.** It is recorded as a gap in `EVAL_REPORT.md` §10.

### 6.5 `features/population/` — the genetic-rescue optimizer (656 lines)

**Question:** with 12 animals left, which pairing plan actually works?

Four arms on **shared random-number streams**, so a difference is attributable to the
intervention and not to the draw:

| Arm | What it models |
|---|---|
| **A** | random mating — the mandatory baseline |
| **B** | minimum-kinship optimal contribution pairing |
| **C** | B plus CRISPR allele rescue, carrying its off-target cost |
| **D** | C under the warmed carrying capacity and thermal stress |

Core mathematics:

```python
def _effective_size(n, sex_ratio):        # Wright's formula
    f = max(1, int(round(n * sex_ratio)))
    m = max(1, n - f)
    return (4.0 * m * f) / (m + f)        # Ne = 4·Nm·Nf / (Nm + Nf)
```

`_expected_he(genotypes, n_alleles)` is expected heterozygosity, `He = 1 − Σpᵢ²`, averaged
over loci. It is vectorised into a single `np.bincount` over `(locus·n_alleles + allele)`
— the previous per-locus `np.unique` was the simulator's hot spot.

`_simulate(cfg, arm, rep)` runs the Wright–Fisher generation loop with inbreeding
depression (in lethal equivalents), an Allee term for mate-finding failure at small N,
environmental variance, and catastrophes.

**Live result (seed 20260101, 12 founders, 50 generations, 20 replicates/arm):**

| Arm | He retained | Extinction risk |
|---|---|---|
| A random mating | 0.409 | 75.0 % |
| B min-kinship pairing | 0.5917 | 5.0 % |
| C + CRISPR rescue | 0.7549 | **0.0 %** |
| D = C under +2.5 °C | 0.5133 | 40.0 % |

Arm D is the point of the whole system: the genetic fix works, and then climate takes
most of it back.

### 6.6 Spatial engines

| Module | Algorithm | Question answered |
|---|---|---|
| `features/weaklinks/` (350) | bridge / articulation detection | which single cell, if lost, splits one patch into two? |
| `features/critical_habitat/` (368) | **Tarjan** articulation points, O(V+E) | same question, interactive, with its own `preview.html` on port 8766 |
| `features/corridor/` (645) | multi-source **Dijkstra** + **Kruskal** MST | cheapest routes to reconnect separated patches |
| `features/corridors/` (330) | least-cost routes with restoration cost | what would it cost to restore each route? |

**Reference result:** removing one bridge cell cuts the largest connected region from 19
cells to 9 — losing 5.26 % of the area costs ~53 % of the connectivity. On the real
Central India landscape: 104/192 suitable cells, 12 articulation bridges (1.68 ms), 2
Kruskal MST corridors covering 1,800 km², connectivity 0.8173 → 0.9811, **64.1 % resistance
savings** against straight-line paths.

### 6.7 `features/inspector/` — sequence inspection and literature (548)

Separates **real calculated statistics** (FASTA validation, length, nucleotide
composition, GC %, ambiguous base detection, sliding-window GC) from **clearly labelled
illustrative synthetic** trajectories. `evidence.py` queries Europe PMC and
`copilot.py` an LLM — both **opt-in**, both outside the arithmetic path.

### 6.8 `features/pipeline/` — the coupled run (204)

The shortest engine, because it only orchestrates. It runs the four stages in order and
passes real values between them:

```
genomics ──deleterious load, donor alleles──▶ crispr
crispr   ──rescue efficiency, off-target penalty──▶ habitat
habitat  ──K baseline, K warmed, thermal stress──▶ population
```

`_prefix(stage, items)` namespaces every metric and citation id per stage, so `GN-M1` and
`CR-M1` cannot collide. `tests/test_integration.py::test_handoff_values_actually_travel_between_stages`
asserts the values really move — otherwise "coupled" would be decoration.

---

## 7. `server.py` — the HTTP layer (≈700 lines)

| Piece | Role |
|---|---|
| `FEATURES` | the registry: id → label and blurb |
| `load_feature(fid)` | dynamic import + reload |
| `RunStore` | immutable saved runs; `.runs/` locally, memory or `/tmp` when serverless |
| `_default_runs_dir()` / `_is_serverless()` | detect Vercel's read-only filesystem and degrade gracefully instead of crashing at import |
| `PRESETS` | named example inputs that fill the form |
| `STATIC_PREFIXES` / `STATIC_SUFFIXES` | the static allowlist |
| `build_facts(run)` + `INTENTS` + `answer(run, question)` | **Ask DREAMON** |
| `Handler` | the request router |

Routes: `/api/run`, `/api/runs`, `/api/runs/<id>`, `/api/features`, `/api/presets`,
`/api/ask`, `/api/explain`, `/api/provenance/<id>`, `/api/benchmarks`, `/api/species`,
`/api/evidence`, `/api/inspect`, `/api/labguide`, `/api/export/<id>`, `/api/copilot`,
plus `/`, `/dashboard`, `/start`, `/field` and `/mcp`.

**Ask DREAMON is not a chatbot.** `build_facts()` flattens a saved run into facts;
`answer()` matches the question by deterministic keyword retrieval against *that run's*
facts. No language model, no key, no inference. An unmatched question returns **zero
facts** rather than a plausible sentence.

**Security note.** Static serving is allowlisted by prefix and suffix, so `/server.py`
and `/.env` return 404 on the deployed copy. Verified.

### `mcp_server.py`

The same engines as **11 MCP tools**, so a conservation department can drive DREAMON from
their own AI assistant:

`compare_orthologs`, `audit_crispr_offtargets`, `simulate_habitat_warming`,
`inspect_wildlife_crossings`, `find_habitat_weaklinks`, `plan_wildlife_corridors`,
`optimize_population_rescue`, `run_coupled_rescue_pipeline`, `explain_run`,
`explain_figure`, `list_runs`.

It imports the registry, loader and store from `server.py` and both transports (stdio
JSON-RPC 2.0 and Streamable HTTP at `/mcp`) delegate to one `handle()`, so the web app and
the assistant cannot drift apart. `tests/test_mcp.py` asserts parity.

---

## 8. Frontend

**`web/`** — zero build step, plain ES modules. `web/app.js` is the shell; each feature's
`features/<name>/panel.js` is imported on demand and owns its own form and result
rendering. `web/shared/charts.js` and `web/shared/biovis.js` draw inline SVG by hand —
no chart library. `web/theme.css`, `web/components.css` and `web/workspace.css` hold the
forest palette in light and dark.

**`field/`** — the installable field app. `sw.js` is a cache-first service worker for the
shell that **never caches `/api/`**; `i18n.js` holds English, Marathi and Hindi;
`map.js` uses OpenStreetMap tiles (not Google Maps, which would break the offline
guarantee); incidents queue locally when there is no signal.

> Open gap: the Marathi and Hindi **incident category wording** has not been reviewed by a
> native speaker. Those strings are marked `REVIEW` in `field/i18n.js`.

---

## 9. `data/` vs `real_data/` — the scoring boundary

There is **no model training in this project**, so there is no train/dev/test split and no
leakage in the machine-learning sense. What exists is a *scoring* boundary, and it is
worth stating plainly:

| Source | Ground truth? | Used for |
|---|---|---|
| `data/` | **yes, planted by us** | scoring correctness: 12/12 variants, 11/11 off-targets, 2/2 decoys |
| `real_data/` | no | proving the same code path runs on real Ensembl / NCBI / GBIF / ERA5 data |
| anything a judge uploads | no | the engine recomputes everything; the gate **downgrades itself** |

The synthetic fixtures are not a shortcut — they are the measuring instrument. You can
only claim "recovered 12 of 12" if you know what the 12 were. Real data proves the code
runs in the real world; planted truth proves it is right.

**Verified on a genuinely fresh input** (an ortholog pair generated from a seed this
repository has never used, 22 single-nucleotide edits):

```
identity        98.171 %
substitutions   22   (planted 22)
indels           0
nonsynonymous   10   (planted 10)
synonymous      12   (planted 12)
→ EXACT RECOVERY
```

And when the same engine is handed input it cannot score, the gate reports:

```json
{ "id": "molecular-comparison", "state": "partial",
  "evidence": "… uploaded input has no planted ground truth, so correctness is
               shown by the cached audit run instead" }
```

It declines to claim `met`. That behaviour is the system working, not failing.

---

## 10. `tests/` — 30 files, 482 checks

```bash
python -m pytest -q tests/        # 482 passed
```

| Area | Files |
|---|---|
| contract & envelope | `test_contract.py`, `test_envelope_passthrough.py` |
| genomics | `test_genomics.py`, `test_genomics_ancient.py`, `test_genetic_code.py`, `test_tiering.py`, `test_constraint.py` |
| CRISPR | `test_crispr.py` |
| population | `test_population.py` |
| habitat & spatial | `test_habitat_climate.py`, `test_habitat_conservation.py`, `test_habitat_tools.py`, `corridor/`, `critical_habitat/` |
| integrity | `test_decision.py`, `test_eligibility.py`, `test_provenance.py`, `test_sensitivity.py` |
| surfaces | `test_integration.py`, `test_mcp.py`, `test_presets.py`, `test_field.py`, `test_ask.py`, `test_hosted_history.py` |
| external checks | `test_crosschecks.py`, `test_real_data.py`, `test_stage_rehearsal.py` |
| **unseen input** | **`test_unseen_input.py`** — plants its own ground truth from seeds no other test uses, so nothing can be replayed from a fixture |

`test_presets.py` exists because of a real bug: a CRISPR preset silently filled nothing
(the textarea had no `name` attribute), so the note claimed a "real Ensembl locus" while
the run actually used the synthetic genome. The test was confirmed to fail when the bug is
reintroduced.

---

## 11. Verifying any number yourself

```bash
python server.py                                   # dashboard on 127.0.0.1:8765
python -m pytest -q tests/                         # 482 checks
python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42
python scripts/benchmark.py                        # the speed and memory table
python scripts/validate_population.py              # vs msprime 1.4.5
python scripts/crosscheck_alignment.py             # vs Biopython 1.89
python real_data/run_real_tests.py                 # the real-data bundle
```

External agreement, from `EVAL_REPORT.md` §9:

| Check | Against | Result |
|---|---|---|
| Wright–Fisher drift | msprime 1.4.5 | mean 2.74 %, worst 4.85 % |
| Banded alignment | Biopython 1.89 | worst 0.116 percentage points over 4 ortholog pairs |
| Off-target scan | exhaustive search | provably identical hit set |
| Phylogeny sanity | known felid tree | tiger–lion 98.386 % > tiger–cat 97.834 % ✓ |

`requirements-dev.txt` holds `msprime` and `biopython`. They are **dev-only**: the product
never imports them, so the offline guarantee is unaffected.

---

## 12. Changing things safely

1. **Adding an engine:** create `features/<name>/feature.py` with `run(payload)`, add the
   id to `FEATURES` in `server.py`, add `panel.js`. The envelope wraps you automatically.
2. **Never return a bare `0` for missing data.** Return `None` / `"unknown"` and let the
   totals exclude it. Several tests assert this.
3. **Never claim a gate without evidence** — `validate_gates` raises.
4. **Do not add a dependency to the arithmetic path.** `numpy` and the standard library
   are the budget. Anything else goes in `requirements-dev.txt`.
5. **A new citation id must resolve**, or `shared/provenance.py` reports it as a defect.
6. **Run the suite before pushing.** File ownership is disjoint per teammate
   (`docs/harness/`), so conflicts should be rare.

---

## 13. Known gaps

Kept here, and in `EVAL_REPORT.md` §10, rather than hidden.

| Gap | Why it is still open |
|---|---|
| Population founders are synthetic | real studbooks and SNP panels sit inside breeding programmes and need an institutional relationship |
| On-target scoring is not calibrated | Doench Rule Set 2 cannot be refitted from the paper alone |
| Cas-OFFinder was not run | it ships as a platform binary, which would break the offline guarantee |
| Trophic ratio is 0.9575, below 1 | must not be called amplification; see §6.4 |
| Rare IUPAC codes are refused | `B D H K M R S V W Y` are rejected while `N` is accepted; a judge uploading an archival sequence carrying them cannot proceed. The refusal is readable, so it is a functional gap rather than a crash |
| Marathi and Hindi field wording unreviewed | the incident categories have not been checked by a native speaker |
| Serverless cold start | on the hosted copy the first heavy run after idle can time out; press Run again, or run locally |
