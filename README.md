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

```bash
python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42   # one-command evaluator
python -m pytest tests/ -q                                             # 81 tests
python scripts/benchmark.py                                            # measured benchmarks
```

Requires Python 3.12+ with `numpy`. Everything else is the standard library.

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
  habitat/             ecological digital twin
web/                   zero-build ES-module shell, SVG charts, evidence drawer
data/                  cached offline fixtures with planted ground truth
scripts/               benchmark.py, make_fixtures.py
tests/                 81 unit, integration, negative and repeatability tests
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

This is a prototype for conservation staff and a decision-support tool, not a
validated scientific instrument. Nothing here should drive a laboratory or field
decision without wet-lab validation.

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
