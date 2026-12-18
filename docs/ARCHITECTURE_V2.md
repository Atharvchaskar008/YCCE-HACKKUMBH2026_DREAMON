# DREAMON Architecture v2 — SDG-02 Genetic Rescue & Ecological Rewilding OS

> **Editable Team Blueprint (YCCE HackKumbh 2026 | Track SDG-02)**
> Designed to upgrade the initial v1 scaffold (`server.py`, `web/`, `shared/envelope.py`, `features/population/`) into a full **100/100** submission satisfying every mandatory gate, baseline, and live-stage test in the HackKumbh 2026 Participant Handbook (pages 3–7, 35–37, 44).

---

## 1. Strategic Decisions & Alignment with Handbook

1. **No From-Scratch Deep Learning / LLM Math:**
   - Per Handbook p. 4, **from-scratch model training is not required** for SDG-02, and LLMs are **permitted only for optional narration** (never for alignment, off-target scoring, or simulation).
   - Every core score comes from deterministic/seeded scientific computation on real inputs.
2. **Preserve What Works in v1, Fix the 55-Point Gap:**
   - **Keep:** `server.py` (fast local `ThreadingHTTPServer`), `.runs/` immutable run history, `shared/envelope.py` SHA-256 provenance, `web/` light/dark UI + SVG chart engine (`charts.js` already supports `line`, `bar`, and spatial `grid`), and `features/population/` core.
   - **Fix immediately:**
     - Remove v1's self-disqualifying `"molecular-comparison: open"` and `"crispr-design-specificity: open"` project gates and update the top banner in `web/index.html`.
     - Replace `evidence` (file-hash-only) with real **`genomics` (Comparative Genomics — 30 pts)** and **`crispr` (Multiplex CRISPR Safety — 25 pts)**.
     - Upgrade **`population`** so it explicitly benchmarks **optimal founder pairing + allele rescue vs. random mating** over 50–100 generations from 12 founders (mandatory p. 36 pass/fail gate!).
     - Build **`habitat`** (Ecological Rewilding Digital Twin with `+2.5°C` shock + trophic/carbon modeling) and couple its carrying capacity $K(t, \Delta T)$ into **`population`**.
     - Add **`pipeline`** (one-click coupled run for live unseen judge FASTA + `+2.5°C` demo), **`run_eval.py`** (single-command CLI evaluator required by p. 6 & p. 44), **`scripts/benchmark.py`**, and **`EVAL_REPORT.md`**.
3. **Runtime Libraries Policy:**
   - Core server and UI remain zero-build (`http.server` + vanilla ES modules).
   - Python scientific stack can use **stdlib + already-installed `numpy` / `scipy`** (verified available in local Python 3.14) with deterministic pure-Python fallbacks so `python server.py` and `python run_eval.py` start offline in seconds with zero external API keys or network calls.

---

## 2. Coupled System Architecture

```text
Unseen Inputs (Stage / Upload / Cached RefSeq+WorldClim)
  ├── Orthologous FASTA pair (Endangered/Extinct vs. Living Surrogate) [+ optional GFF]
  ├── Surrogate locus / genome FASTA for PAM scanning
  └── Spatial climate/habitat grid or GBIF+WorldClim raster/CSV + ΔT (+2.5 °C)
          │
          ▼
[1] features/genomics/feature.py   (30 pts — Comparative Diff Engine)
  • Fast k-mer/minimizer anchor + banded Needleman-Wunsch / Gotoh alignment
  • 6-frame / ORF codon scan -> isolates fixed nonsynonymous edits vs. neutral/synonymous drift
  • Outputs: % identity, SNP/indel list, Ti/Tv, candidate functional edit sites + donor alleles
          │  (candidate edit loci & deleterious load)
          ▼
[2] features/crispr/feature.py     (25 pts — Multiplex CRISPR Safety Designer)
  • Dynamic PAM scan (NGG default, configurable e.g. TTTV)
  • On-target efficiency scoring (Doench Rule Set 2 / Azimuth sequence & GC/seed features)
  • Fast k-mer seed-index + mismatch/bulge genome scan -> exact mismatch coordinates & CFD/MIT risk
  • Explicit audit flag for high-off-target / planted decoy guides
  • Ranks minimal collision-free multiplex gRNA set + aggregate edit success / off-target penalty
          │  (rescue allele boost + off-target fitness penalty)
          ├───────────────────────────────────────────────────────────┐
          │                                                           ▼
[3] features/habitat/feature.py    (20 pts shared — Ecological Digital Twin)
  • Baseline vs. +ΔT (+2.5 °C) Habitat Suitability Index (thermal niche + precip + fragmentation)
  • Trophic & ecosystem carbon-storage projection coupled to suitability & area
  • Outputs: dynamic carrying capacity K(t, ΔT), thermal-stress survival multiplier, 2D spatial grids
          │  (K_baseline, K_warmed, survival stress)
          ▼
[4] features/population/feature.py (20 pts shared — Population Genetic-Rescue Optimizer)
  • 12-founder bottleneck -> 50–100 generations, paired Monte Carlo replicates (fixed seeds)
  • Compares 4 arms:
      (A) Random Mating (mandatory baseline)
      (B) Optimal Founder Pairing (min-kinship / optimal contribution)
      (C) Optimal Pairing + Multiplex CRISPR Allele Rescue (with off-target penalty from [2])
      (D) Arm C under +2.5 °C Climate Shock + Habitat Corridor (coupled from [3])
  • Proves statistically higher He, lower inbreeding F, and lower extinction probability vs. Arm A
  • Validates neutral drift against analytical Wright-Fisher H(t) = H(0)*(1 - 1/(2*Ne))^t
          │
          ▼
[5] features/pipeline/feature.py   (End-to-End Coupled Orchestrator)
  • Single request / UI tab & CLI entry (`run_eval.py`) chaining [1] -> [2] -> [3] -> [4]
```

---

## 3. Target Repository Layout (After v2 Upgrade)

```text
YCCE FINAL/
├── README.md
├── EVAL_REPORT.md                 # One-page benchmark & baseline report (commit SHA tagged)
├── run_eval.py                    # Single-command CLI reproducibility & stage verifier
├── server.py                      # Local HTTP server + API + deterministic grounded Q&A
├── docs/
│   ├── ARCHITECTURE_V2.md         # This editable blueprint
│   └── dreamon/harness/CONTRACT.md
├── data/                          # Cached offline open datasets (NCBI RefSeq / Zoonomia / GBIF / WorldClim excerpts)
│   ├── genomics/                  # Real orthologous FASTA pairs + synthetic planted-variant test suite
│   ├── crispr/                    # Reference surrogate loci + planted high-off-target audit guides
│   └── habitat/                   # Cached bioclimatic / spatial suitability grids + species niche metadata
├── shared/
│   └── envelope.py                # Result schema, SHA-256 digest, gate validation
├── features/
│   ├── genomics/                  # feature.py + panel.js (Comparative Diff Engine)
│   ├── crispr/                    # feature.py + panel.js (Multiplex CRISPR Safety Designer)
│   ├── population/                # feature.py + panel.js (Genetic-Rescue Optimizer)
│   ├── habitat/                   # feature.py + panel.js (Ecological Rewilding Digital Twin)
│   └── pipeline/                  # feature.py + panel.js (Coupled End-to-End Rescue Workbench)
├── web/
│   ├── index.html, app.js, styles.css
│   └── shared/                    # ui.js, render.js, charts.js (SVG line/bar/grid + sequence diff view)
├── scripts/
│   └── benchmark.py               # Runtime, memory, naive-vs-indexed speedup & baseline verification
└── tests/                         # Unit + integration + pass/fail gate tests per module
```

---

## 4. Suggested 4-Person Ownership Split (Editable with Teammates)

| Owner | Module / Scope | Key Deliverable & Pass/Fail Gate |
|---|---|---|
| **Member 1 (Genomics)** | `features/genomics/`, `data/genomics/`, `tests/genomics/` | Real FASTA alignment + nonsynonymous vs. neutral drift filter on unseen ortholog pairs |
| **Member 2 (CRISPR)** | `features/crispr/`, `data/crispr/`, `tests/crispr/` | PAM scan + Doench on-target + genome-wide k-mer off-target scan flagging planted guides with exact mismatch coordinates |
| **Member 3 (Population)** | `features/population/`, `tests/population/` | Optimal pairing + allele rescue over 50–100 gen from 12 founders strictly beating random mating on $H_e$ and extinction risk |
| **Member 4 / Lead (Habitat + Integration + Benchmarks)** | `features/habitat/`, `features/pipeline/`, `server.py`, `web/`, `run_eval.py`, `scripts/benchmark.py`, `EVAL_REPORT.md` | `+2.5°C` spatial digital twin + trophic/carbon model coupled to population, UI workbench, CLI evaluator, benchmarks & freeze SHA |

---

## 5. Mandatory Verification Checklist Before Freeze Commit (Handbook p. 36 & p. 44)

- [ ] **Authentic Comparative Genomics:** Run on unseen ortholog FASTA pair; extracts coding nonsynonymous edits vs. neutral drift (zero mocked text).
- [ ] **CRISPR Off-Target Audit:** Catches 100% of planted high-off-target guide sequences with **exact mismatch coordinates** and ranks safe multiplex set.
- [ ] **Population Genetic Rescue:** Across 50+ generations from 12 founders (fixed seed replicates), optimal pairing/rescue beats random mating on $H_e$ and extinction probability.
- [ ] **Climate Shock (`+2.5°C`):** Habitat suitability grids, trophic/carbon estimate, and carrying capacity $K$ update dynamically and propagate into population recovery.
- [ ] **Benchmarks & `EVAL_REPORT.md`:** `scripts/benchmark.py` and `python run_eval.py --input ... --seed 42` reproduce headline metrics offline from cached data with zero network calls.
