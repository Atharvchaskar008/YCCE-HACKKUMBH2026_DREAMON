# DREAMON — Teammate Onboarding & Collaboration Guide

**YCCE HackKumbh 2026 | Track: SDG-02 (Comparative Genomics & Genetic Rescue OS)**

Welcome to the repository. This file explains in plain language what the project does, what is already built, how to work safely without merge conflicts, how we write Git commits, and what every teammate needs ready for the **2:00 PM evaluation**.

For deeper engineering specs, see:
- [docs/BUILD_PLAN_1230.md](docs/BUILD_PLAN_1230.md) — Current build status, verified measurements, and remaining tasks before 12:30 PM.
- [docs/ARCHITECTURE_V2.md](docs/ARCHITECTURE_V2.md) — End-to-end 100-point rubric architecture and 4-person module breakdown.
- [docs/dreamon/harness/CONTRACT.md](docs/dreamon/harness/CONTRACT.md) — Original wire format (`dreamon.request.v1` / `dreamon.result.v1`) and UI helper contract *(note: `shared/envelope.py` has already upgraded gates to v2 where gates are earned with evidence)*.

---

## 1. What We Are Building (In Plain Language)

When a wildlife species shrinks to **12 surviving individuals**, conservation scientists face two simultaneous risks:
1. **Genetic collapse:** Random breeding within 12 founders drops heterozygosity, raises inbreeding, and traps harmful mutations.
2. **Climate stress (+2.5°C warming):** Even genetically healthy populations can die out if warming shrinks suitable habitat and lowers carrying capacity.

**DREAMON** connects four real scientific modules (no hardcoded answers, no LLM arithmetic) so wildlife officials can test rescue strategies before touching a real animal:

1. **Comparative Genomics (`features/genomics/` — 30 pts):** Aligns orthologous DNA pairs (endangered species vs. closest living surrogate) using k-mer anchors + banded Needleman-Wunsch, then scans reading frames to isolate functional nonsynonymous edits from neutral drift.
2. **CRISPR Off-Target Safety (`features/crispr/` — 25 pts):** Scans surrogate genomes for PAM sites (`NGG`, `NG`, `NGA`, `TTTV`), computes on-target efficiency, runs genome-wide off-target mismatch scanning returning exact coordinates and mismatch offsets, and flags high-off-target decoy guides.
3. **Population Genetic-Rescue Optimizer (`features/population/` — 20 pts shared):** Runs paired Monte Carlo diploid simulations from 12 founders across 50–100 generations comparing four arms: *(A)* random mating baseline, *(B)* optimal minimum-kinship pairing, *(C)* optimal pairing + CRISPR allele rescue (carrying off-target penalty), and *(D)* Arm C under `+2.5°C` warming.
4. **Ecological Digital Twin (`features/habitat/` — 20 pts shared):** Simulates spatial Habitat Suitability Index (HSI) grids under baseline vs. `+2.5°C` climate stress (keeping unsurveyed cells explicitly marked `"unknown"` rather than zero) to compute habitat impact and carrying capacity.
5. **Coupled Workbench (`features/pipeline/` — in progress):** Links Stages 1 → 2 → 3 → 4 into one end-to-end run for the live stage test.

---

## 2. Quick Start on Your Machine

```bash
git clone https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON.git
cd YCCE-HACKKUMBH2026_DREAMON
python server.py
```

Then open **http://127.0.0.1:8765** in your browser.

- **Python environment:** Uses Python 3.12+ standard library + `numpy` (already used in `shared/bio.py` and `features/population/feature.py`). Zero external API keys or internet calls are needed at runtime.
- **Offline fixtures:** Deterministic test sequences and planted off-target ground truth live in `data/genomics/` and `data/crispr/` (generated via `scripts/make_fixtures.py`).

---

## 3. How to Contribute Without Merge Conflicts

To avoid breaking each other's code during the hackathon:

1. **Create your own branch before editing:**
   ```bash
   git checkout -b feature/<your-name>-<module>
   ```
2. **Respect module boundaries:**
   - Core lead files: `server.py`, `shared/`, `web/`, `scripts/`, `README.md`, `EVAL_REPORT.md`.
   - Your owned feature/extension folder: create files inside `features/<your-module>/`, `tests/<your-module>/`, `docs/<your-module>/`, and `data/<your-module>/`.
   - If you need a new tab registered in `server.py` (`FEATURES`), coordinate with the lead instead of editing `server.py` directly on multiple branches.
3. **Follow the three graded contract rules in any `feature.py`:**
   - **Deterministic:** Always seed RNGs from `payload["seed"]` (never unseeded global `random`).
   - **Unknown ≠ Zero:** Missing or uncomputable cells must be `"unknown"` (or `null` in grid charts), never `0` or `""`.
   - **Every metric cites:** Each metric entry must list `"cites": ["ID-S1"]` pointing to a real entry in `citations`.

---

## 4. Natural-Language Commit Convention

Every commit in this repository should read like clear English explaining **what changed, why it matters, and any measured verification**, rather than vague `wip` or `fix` messages.

**Format:**
```text
<Imperative summary in plain English (under 72 characters)>

<1–3 short paragraphs explaining what was built or fixed, why that design choice
was made, and any verified test/benchmark numbers.>
```

**Examples:**
- `Initialize repository with README.md`
- `Make the population optimizer a four-arm diploid genetic-rescue benchmark`
- `Add teammate onboarding guide and natural-language commit workflow`

---

## 5. Checklist for the 2:00 PM Judge Evaluation

Before 2:00 PM, every teammate should be able to explain their owned area in 30–60 seconds:
- **Problem & biological/ecological meaning:** What question does your module answer for conservation scientists?
- **Algorithm & alternatives:** Why did you choose this algorithm (e.g., k-mer anchor + banded NW vs. naive NW; paired RNG streams vs. independent runs) and what trade-off did you accept?
- **Anti-cheating / grounding proof:** How do we know nothing is hardcoded or LLM-invented? (Show dynamic unseen FASTA parsing, exact off-target coordinates, and SHA-256 `inputs_digest` + citations.)
- **Known limitation & next step:** One limitation you documented honestly and what your module passes to the next stage.
- **Documentation:** Write your short module summary in `docs/<your-module>/EXPLAIN.md`.
