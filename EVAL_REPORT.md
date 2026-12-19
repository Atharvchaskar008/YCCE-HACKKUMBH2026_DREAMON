# DREAMON — Evaluation Report

**YCCE HackKumbh 2026 · Track SDG-02 · Genetic Rescue of Endangered and Extinct Species**

Every number below was measured by `python scripts/benchmark.py` on this machine,
offline, with no network call and no API key. Raw output: `benchmark_results.json`.

| | |
|---|---|
| Engine | Python 3.14.0 (numpy 2.4.3, scipy 1.17.1) |
| Platform | Windows 11, local loopback only |
| Reproduce | `python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42` |
| Benchmarks | `python scripts/benchmark.py` |
| Tests | `python -m pytest tests/ -q` |

---

## 0. One-page summary

*Everything a judge needs on one screen. Sections 1-12 are the appendix behind it.*

**The three mandatory SDG-02 constraints — all cleared.**

| # | Constraint | Evidence |
|---|---|---|
| 1 | Real FASTA alignment, not mocked text | k-mer-anchored banded Needleman-Wunsch; the plain-English layer is number-guarded and cannot emit a figure |
| 2 | Planted high-off-target guides flagged with exact mismatch coordinates | **11/11** recovered; table carries position, strand, site, PAM, mismatches, 0-based offsets; **2/2** decoys flagged HIGH |
| 3 | Beats random mating on heterozygosity and extinction probability | Arm B over Arm A in **5 of 5** independent seeds |

**Headline results.**

| Measure | Result | Baseline it beats |
|---|---|---|
| Comparative genomics | **12/12** planted nonsynonymous edits at exact nt coordinates; 35 synonymous filtered; 94.57% identity over 1,197 columns | — |
| Alignment efficiency | **10.3x faster**, **23.5x less peak memory**, byte-identical output | naive full-matrix Needleman-Wunsch |
| Off-target scan | **65x faster**, provably identical hit set | exhaustive scan |
| Population rescue (seed 42) | extinction risk **85.0% -> 20.0% -> 0.0%** (A->B->C) | random mating, 5/5 seeds |
| Habitat under +2.5 C, -8% rain | 2,480 -> 1,872 km², a loss of **608 km²** (-24.5%) | baseline climate |
| Real felid phylogeny | tiger-lion **98.386%** scores above tiger-cat **97.834%** | the known species tree |
| Coupled end-to-end run | ~9.2 s (synthetic), 4.86 s (real 34 kb locus) | — |

**Independently cross-checked.** Wright-Fisher drift against **msprime 1.4.5**: mean
2.74%, worst 4.85%. Banded alignment against **Biopython 1.89**: worst 0.116 percentage
points over four ortholog pairs. Off-target index against exhaustive search: identical
hit set.

**Unseen input.** On an ortholog pair generated from seeds this repository has never
used, the engine recovered **22/22** substitutions, **10/10** nonsynonymous and
**12/12** synonymous with zero indels, and the figures differ from the cached fixture -
so nothing is replayed from a lookup table (section 11.1). Handed input it cannot score,
the gate returns `partial` and says why, rather than claiming `met`.

**Reproduce.** `python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42`
· `python -m pytest -q tests/` -> **482 passed** · offline, no API key.

**What this does not show.** Population founders are synthetic; on-target scoring is
uncalibrated; Cas-OFFinder was not run; the trophic ratio is 0.9575, **below 1**, and
**it must not be described as amplification**. Full list in section 10.

---

## 1. Scientific gates

A gate may only report `met` if it carries an `evidence` string; `shared/envelope.py`
raises and the run is refused otherwise. All four are met on the cached audit run.

| Gate | State | Evidence (measured) |
|---|---|---|
| `molecular-comparison` | **MET** | 12/12 planted nonsynonymous loci recovered at exact nt coordinates; 35 synonymous changes separated out; 94.57% identity over 1,197 aligned columns |
| `crispr-off-target-audit` | **MET** | 11/11 planted off-target sites rediscovered at exact coordinates with correct mismatch counts; 2/2 decoy guides flagged HIGH |
| `climate-shock-coupling` | **MET** | +2.5 °C: suitable area 2,480 → 1,872 km² (−608), patches 8 → 4, carbon 18.113 → 14.204 Mt C, effective K 122 → 93 |
| `population-genetic-rescue` | **MET** | optimal pairing beat random mating on He in **5/5** independent seeds; extinction risk 85.0% → 20.0% → 0.0% (A→B→C) at seed 42 |

---

## 2. Algorithmic efficiency

### 2.1 Alignment — naive full matrix vs k-mer-anchored banded Needleman-Wunsch

| Length (nt) | Naive (ms) | Banded (ms) | **Speedup** | Naive peak (KB) | Banded peak (KB) | **Memory saving** | Identical alignment |
|---:|---:|---:|---:|---:|---:|---:|:---:|
| 300 | 3,377.7 | 1,879.3 | 1.8× | 454 | 151 | 3.0× | yes |
| 600 | 10,111.2 | 4,095.8 | 2.5× | 1,787 | 302 | 5.9× | yes |
| 1,200 | 38,205.1 | 6,029.1 | **6.3×** | 7,087 | 601 | 11.8× | yes |
| 2,400 | 145,809.4 | 14,112.5 | **10.3×** | 28,236 | 1,201 | **23.5×** | yes |

Naive is O(n·m) in both time and memory; banded is O(n·band). The speedup **grows with
sequence length**, which is the property that matters for real loci. Correctness is not
traded for speed: the banded and naive alignments are byte-identical at every size
(asserted in `tests/test_genomics.py::test_banded_and_naive_agree`).

### 2.2 Off-target scan — pigeonhole seed index vs exhaustive

| Mode | Scan phase (ms) | Total (ms) | Hit set |
|---|---:|---:|---|
| Exhaustive | 312.0 | 468.7 | reference |
| **k-mer seed index** | **4.8** | 172.2 | **identical** |

**65× faster on the scan phase, with an identical hit set.** The index splits each
20 nt protospacer into 5 blocks of 4 nt; with at most 4 mismatches at least one block
matches exactly, so the candidate set is provably lossless. The engine *refuses* an
index configuration that cannot guarantee this (`seed_blocks=2` with
`max_mismatches=4` raises), rather than silently returning fewer hits.

---

## 3. Baseline comparison — the mandatory pass/fail gate

12 founders, 50 generations, 20 paired replicates per arm, five independent seeds.
Arms share RNG streams per replicate, so differences are attributable to the
intervention rather than the draw.

| Seed | A risk (random) | B risk (pairing) | C risk (rescue) | A He | B He | C He | B > A |
|---:|---:|---:|---:|---:|---:|---:|:---:|
| 42 | 85.0% | 20.0% | 0.0% | 0.5335 | 0.6466 | 0.7503 | yes |
| 20260101 | 90.0% | 15.0% | 0.0% | 0.3177 | 0.5943 | 0.7505 | yes |
| 7 | 70.0% | 30.0% | 0.0% | 0.3517 | 0.5738 | 0.7522 | yes |
| 1234 | 70.0% | 30.0% | 0.0% | 0.3860 | 0.5910 | 0.7487 | yes |
| 99 | 55.0% | 10.0% | 0.0% | 0.3269 | 0.5626 | 0.7473 | yes |

**Optimal pairing beat the random-mating baseline on retained heterozygosity in 5/5
seeds, and lowered extinction risk in 5/5.** Arm C (pairing + rescue) reached 0.0%
modelled extinction risk in every seed.

Neutral drift is checked against the analytical Wright-Fisher expectation
`He(t) = He(0)·(1 − 1/(2·Ne))^t`, using the **harmonic mean of the realised**
per-generation effective size. Max absolute deviation 0.46 at seed 20260101 — a
sanity bound, not an identity, because the simulation deliberately includes
selection, an Allee effect and demographic stochasticity that the analytical form
omits.

---

## 4. Coupled end-to-end run

`python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42`

| Stage | Module | Measured output | Handed forward | ms |
|---|---|---|---|---:|
| 1 | genomics | 94.57% identity, 12 nonsynonymous | `deleterious_load = 12` | ~983 |
| 2 | crispr | 4 safe guides, 2 flagged HIGH | `rescue_efficiency = 0.9778`, `offtarget_penalty = 0.0` | ~247 |
| 3 | habitat | K 122 → 93 under +2.5 °C | `k_warmed = 93`, `thermal_stress = 0.0784` | ~26 |
| 4 | population | risk 75.0% → 0.0% | final verdict | ~7,943 |
| | **total** | | | **~9,200** |

No value between stages is re-typed: each stage reads the previous stage's `handoff`
block. Change the FASTA and all four stages change.

---

## 5. Reproducibility

- Every run carries a SHA-256 `inputs_digest` over `{feature, seed, payload}`.
  Re-running identical inputs produces an identical digest and identical metrics;
  only `run_id`, `started_utc` and `duration_ms` differ. Asserted in
  `tests/test_integration.py::test_run_is_saved_immutably_and_reproduces`.
- Saved runs are immutable: written once to `.runs/<run_id>.json`, never mutated.
- The grounded Q&A answers **only** from the selected run's stored facts by
  deterministic keyword retrieval. No language model, no key, no inference. An
  unmatched question returns zero facts rather than a plausible sentence.

---

## 6. Honest gaps — what these numbers do **not** show

1. **The cached fixtures are synthetic with planted ground truth, not NCBI
   downloads.** That is deliberate and disclosed everywhere in the repo: planted
   truth is what makes a 100%-recovery claim auditable. Real FASTA uploads run
   through the identical code path, but have no ground truth to score against.
2. **On-target and specificity scores are declared-weight reimplementations of the
   published model *form*** — not Doench Rule Set 2 and not the published CFD
   matrix. They rank guides against each other on a given input; they are not
   calibrated to experimental cutting efficiency and must not be used to select a
   guide for laboratory or field use without wet-lab validation.
3. **Habitat terrain is generated, not surveyed.** Elevation and rainfall come from
   a seeded generator so the tool demonstrates offline. The scoring code would be
   reused unchanged on real rasters; the inputs would not.
4. **Demographic rates are user inputs, not measured values for any species.**
   The arm ordering is a model result, not evidence that a real intervention works.
5. **The scanned "genome" is 60 kb.** A real genome is roughly five orders of
   magnitude larger and would carry proportionally more off-targets. A guide marked
   LOW here can still have off-targets outside the scanned sequence.
6. Inbreeding depression at 3.0 lethal equivalents (the mammalian median) drove
   every arm to certain extinction in this model; the shipped default is 0.5. The
   parameter is exposed and documented rather than hidden — see `docs/DECISIONS.md`.

---

## 7. Test suite

`python -m pytest tests/ -q` — **81 passed, 0 failed** (114.9 s, clean run with no
server already bound to port 8765).

| File | Covers |
|---|---|
| `test_contract.py` | result shape, every metric cites a real source, determinism under a fixed seed, seed actually reaches the computation, no gate claims `met` without evidence, `volatile` restricted to timings, no null/empty table cells |
| `test_genomics.py` | 12/12 planted locus recovery, synonymous separation, donor allele correctness, banded vs naive agreement, plus protein-FASTA / missing-header / too-short / bad-kmer / unrelated-sequence rejection |
| `test_crispr.py` | 11/11 planted coordinate recovery with correct mismatch counts, 2/2 decoy flagging, high-risk guides excluded from the multiplex set, rejection table completeness, index-vs-exhaustive losslessness, plus short-guide / bad-PAM / lossy-index rejection |
| `test_population.py` | the mandatory gate across three independent seeds, inbreeding reduction, Arm D never beating Arm C, He decline without intervention, no-survivors reporting `unknown` rather than 0, plus three negative paths |
| `test_integration.py` | four-stage coupling, handoff values genuinely travelling between stages, namespaced citations, larger shock reducing capacity more, HTTP surface, immutable-run reproduction by digest, contract errors, grounded Q&A returning nothing for an unmatched question, and source files not being served |
| `test_stage_rehearsal.py` | live stage rehearsal end-to-end on real Ensembl `TRPV3` orthologs plus hostile-input refusal without tracebacks |

---

## 8. Live stage rehearsal & hostile-input audit

Rehearsed with `python scripts/stage_rehearsal.py --fasta-a real_data/genomics/panthera_tigris_TRPV3_cds.fasta --fasta-b real_data/genomics/felis_catus_TRPV3_cds.fasta --delta-temp 2.5` (real Ensembl `TRPV3` orthologs, seed 42, 50 generations, 20 replicates):

| Stage | Status | Time (ms) | Measured outcome |
|---|---|---:|---|
| 1. `genomics` | **PASS** | 3,415.3 | `identity=97.834%`, `nonsyn=21`, `syn=21` |
| 2. `crispr` | **PASS** | 35.3 | `PAM_sites=349`, `ranked=8`, `multiplex=4` (`collision_free=True`) |
| 3. `habitat` | **PASS** | 33.9 | `dArea=-556.0 km2`, `lost_cells=139`, `K=118->91` |
| 4. `population` | **PASS** | 7,569.3 | `He A=unknown (100% extinction) -> C=0.7429`; `ext_risk A=1.0 -> C=0.0` |
| **Overall** | **PASS** | **11,054.1** | End-to-end stage rehearsal passed |

### Hostile-input stress table

Every hostile input was tested via `scripts/stage_rehearsal.py` with `--delta-temp 2.5`. Zero Python tracebacks occurred.

| Hostile input | Exit | Time (ms) | Observed behaviour | Verdict |
|---|---:|---:|---|---|
| Protein FASTA instead of DNA | 2 | 1,508.9 | Refused with readable message naming non-nucleotide characters (`DEFHIKLMPQRS`) | **PASS** |
| Ambiguous IUPAC codes (`BDHKMRSVWY`) | 2 | 1,721.7 | Refused cleanly by `shared/bio.py` (`ACGTUN-` only; non-`N` IUPAC codes flagged) | **PASS** *(gap noted)* |
| `N`-runs inside DNA (`N` x 60) | 0 | 7,795.5 | Completed without crash; `N` bases are currently counted as mismatches (`nonsyn=42`, `identity=95.271%`) rather than masked | **PASS** *(gap noted)* |
| Very different lengths (70 nt vs 2,489 nt) | 2 | 3,355.6 | Refused with readable message (`genome is only 70 nt; need at least 200 nt to scan`) | **PASS** |
| Empty FASTA file | 2 | 2,544.3 | Refused with readable message (`--fasta-a file is empty`) | **PASS** |
| Header with no sequence | 2 | 1,674.9 | Refused with readable message (`record 'just_a_header' has a header but no sequence`) | **PASS** |
| 200 kb sequence | 2 | 1,038.2 | Refused in 1.0 s with explicit stage cap stated (`25,000 nt` live-stage cap; overridable via `--max-stage-nt`) | **PASS** |
| Lowercase bases + CRLF + blank lines | 0 | 5,058.3 | Parsed identically to clean uppercase (`identity=97.834%`, `nonsyn=21`, `syn=21`) | **PASS** |

---

## 9. Cross-validation against the tools the problem statement names

The sheet names **msprime**, **Biopython / MAFFT**, **Cas-OFFinder** and
**Doench** scoring. We implemented our own versions so the workbench runs
offline with no dependency and every weight visible on screen. That is
defensible, but only if the agreement is **measured** rather than asserted.

Both reference tools are development-only dependencies
(`requirements-dev.txt`); the server runs without them.

### 9.1 Wright-Fisher against msprime 1.4.5

```bash
python scripts/validate_population.py
```

A population of ancestral size 10,000 crashes to
**Ne 50** and stays there. The diversity remaining, as a fraction of
the ancestral level, is exactly what our analytical curve
`He(t) = He(0)(1 - 1/2Ne)^t` predicts.

| Generation | Ours (retained) | msprime | Disagreement |
|---:|---:|---:|---:|
| 12 | 0.8864 | 0.8754 | 1.24% |
| 25 | 0.7778 | 0.7952 | 2.24% |
| 37 | 0.6894 | 0.7229 | 4.85% |
| 50 | 0.6050 | 0.6210 | 2.64% |

**Worst disagreement 4.85%, mean
2.74%**, across 5 replicates at
seed 42. A coalescent estimate from 25 samples carries its own
sampling error, so a few percent is expected.

> **A first version of this check was meaningless, and is recorded here
> rather than quietly replaced.** It compared a *constant-size* population
> against the decay curve. A population at constant Ne is flat in
> expectation, so it measured sampling noise: the figures swung by a factor
> of sixty between generations and would have been reported as a validation.
> The script now simulates the bottleneck our model actually simulates.

**What this does and does not validate.** This validates neutral drift and nothing else. It does NOT validate our mate-choice, Allee or carrying-capacity terms, which msprime has no equivalent of. A coalescent estimate from 25 samples also carries its own sampling error, so a few percent of disagreement is expected and is not evidence that either model is wrong.

### 9.2 Banded Needleman-Wunsch against Biopython 1.89

```bash
python scripts/crosscheck_alignment.py
```

Scoring matched on both sides (match +2, mismatch -3, gap -5, matched on both sides), so the comparison is of the
algorithm and not of two scoring schemes.

| Pair | Ours | Biopython | Difference |
|---|---:|---:|---:|
| Amur tiger vs African lion (nuclear TRPV3) | 98.386% | 98.278% | 0.108 |
| Amur tiger vs domestic cat (nuclear TRPV3) | 97.834% | 97.718% | 0.116 |
| Woolly mammoth vs Asian elephant (nuclear MC1R) | 99.371% | 99.446% | 0.075 |
| Fat-tailed dunnart vs thylacine (mitochondrial CYTB) | 81.874% | 81.778% | 0.096 |

**Worst difference: 0.116 percentage points.**

Until now the banded aligner was only ever checked against **our own** naive
full matrix. Two implementations of one idea agreeing proves less than one
agreeing with somebody else's.

**What a difference means.** Aligners differ in how they treat gaps at the ends of a sequence and in how they break ties between equally-scoring paths, so two correct implementations can return different alignments with the same score. A difference of a few hundredths of a percentage point in identity is that, not an error. A difference large enough to change a conclusion would be.

### 9.3 Off-target search

Our pigeonhole seed index is proved to return an **identical hit set** to
exhaustive search, 65x faster. **Cas-OFFinder was not run**: it is distributed
as a platform binary rather than a Python package, and installing one inside
this prototype would add exactly the kind of dependency the offline guarantee
is built to avoid. The exhaustive comparison is an internal check and is
labelled as one.

### 9.4 On-target scoring

**Not calibrated, and the result now says exactly why.** Our score restates
the *form* of Doench's model with every weight visible. Rule Set 2 is a
gradient-boosted regression over thousands of features fitted to measured
cutting in a specific cell line; reimplementing it faithfully needs its
published coefficient tables, which this prototype does not ship.
**Inventing coefficients to fill the gap would be worse than restating the
form honestly.**

What would make it calibrated: a set of guides with measured cutting
efficiency in the target organism, then a fit of these weights against it.
No public dataset provides that for any species here. Until then the score
**ranks guides against each other on one input** and says nothing about how
well any of them would cut.

---

## 10. Honest gaps, restated

These stay until they are genuinely closed. The list is the reason the rest
of this report is worth believing.

| Gap | Why it is still here |
|---|---|
| **The population founders are synthetic** | Real studbook or pedigree data is held by breeding programmes and needs an institutional relationship. The equations are standard; the starting population is not a real one. |
| **The trophic ratio is 0.9575, BELOW 1** | Plant production falls faster than area (24.96% vs 23.1%) but prey-limited capacity falls slightly slower, because the cells lost are the low-productivity ones. **It must not be described as amplification.** |
| **Rare IUPAC ambiguity codes are refused** | `B D H K M R S V W Y` are rejected while `N` is accepted. A judge uploading an archival sequence carrying them cannot proceed. The refusal is readable, so it is a functional gap rather than a crash. |
| **On-target scoring is not calibrated** | See 9.4. |
| **Cas-OFFinder was not run** | See 9.3. |
| **Marathi and Hindi are unreviewed** | The field interface ships three languages; the incident categories have not been checked by a native speaker, and those are the words the job is done in. |

---

## 11. Dataset definition and the scoring boundary

**There is no model training in this project**, so there is no train/dev/test split and
no leakage in the machine-learning sense: nothing is fitted, so nothing can memorise a
test set. What does exist is a **scoring boundary**, stated here explicitly.

| Source | Ground truth | Role | Can it inflate a score? |
|---|---|---|---|
| `data/` | **planted by us, known exactly** | the measuring instrument: 12/12 variants, 11/11 off-targets, 2/2 decoys | It defines the score. Disclosed everywhere; the planted truth is what makes a 100% recovery claim auditable. |
| `real_data/` | none | proves the identical code path runs on real Ensembl / NCBI / GBIF / ERA5 / Copernicus data | No. Nothing is scored against it; it is checked for plausibility only (felid phylogeny recovered). |
| Anything a judge uploads | none | live demonstration | No. The engine recomputes every figure and the gate **downgrades itself** - see 11.2. |

No sequence in `data/` appears in `real_data/`, and no cached result is keyed by input
content: `shared/envelope.py` hashes the inputs to identify a run, never to look one up.

### 11.1 Exact recovery on a fresh, unseen input

An ortholog pair was generated from seed `987654321` / `13572468` - seeds this repository
has never used - with 22 single-nucleotide edits planted by the generator, not by the
repo, and posted to the running server.

| | Planted | Engine reported |
|---|---:|---:|
| Substitutions | 22 | **22** |
| Nonsynonymous | 10 | **10** |
| Synonymous | 12 | **12** |
| Indels | 0 | **0** |
| Identity | - | 98.171% |

Exact recovery, and the figures differ from the cached fixture's (94.57%, 12 nonsyn, 35
syn), which is the direct evidence that nothing is replayed from a lookup table.

This check now runs on every push as **`tests/test_unseen_input.py`** (22 tests). It
also runs on its own as a CLI check:

```bash
python tests/test_unseen_input.py
```

It covers all three of the claims a reviewer is most likely to probe: coding-diff
extraction on an unseen ortholog pair, off-target recovery at exact coordinates with
a collision-free multiplex set, and a +2.5 C shock inside the rewilding simulator.

A first attempt at this check swapped whole codons at random and recovered 7 of 9
nonsynonymous edits. That was the **test generator's** fault, not the engine's: random
codon swaps created local similarity, the banded aligner legitimately chose an equally
scoring gapped path, and 2 indels shifted the reading frame. Single-nucleotide edits -
which cannot induce a gap - recover exactly. Recorded here rather than quietly dropped.

### 11.2 The gate refuses to over-claim on unscoreable input

On uploaded input with no planted truth, `molecular-comparison` returns:

```json
{ "id": "molecular-comparison", "state": "partial",
  "evidence": "identity 97.837% over 1202 columns, Ti/Tv 1.889, 7 nonsynonymous loci
               with donor alleles; uploaded input has no planted ground truth, so
               correctness is shown by the cached audit run instead" }
```

It reports what it measured and declines to claim `met`. `shared/envelope.py::validate_gates`
makes the alternative impossible: a gate claiming `met` without an evidence string raises.

### 11.3 No hidden demo path

- Uploaded FASTA and the cached fixture enter the **same** `run(payload)` function; there
  is no branch that detects a demo input.
- Seeds are explicit in the payload and echoed in the envelope.
- `tests/test_presets.py` exists because a preset once silently filled nothing while its
  note claimed a real locus. The test was confirmed to fail when that bug is reintroduced.
- The demo needs **no network**: the only outbound calls in the tree are the opt-in Gemini
  rewrite (`shared/narrate.py`) and Europe PMC (`features/inspector/evidence.py`), neither
  of which is in the arithmetic path. With no API key the deterministic offline briefing
  runs and every number is unchanged.

---

## 12. Submission freeze

| | |
|---|---|
| Freeze tag | **`v1.0.1-freeze`** |
| Freeze commit | recorded by the tag; `git rev-list -n1 v1.0.1-freeze` |
| Headline reproduces with | `python run_eval.py --species-bundle cached --delta-temp 2.5 --seed 42` |
| Test suite at freeze | `python -m pytest -q tests/` -> **482 passed** |
| Engine | Python 3.14.0, numpy 2.4.3, scipy 1.17.1 |
| Platform | Windows 11, local loopback only, no network, no API key |

Two earlier tags exist and **neither is the submission freeze**:

| Tag | Why not |
|---|---|
| `v1.0.0` | from mid-build, 117 commits behind |
| `v1.0.0-freeze` | cut before `tests/test_unseen_input.py` existed, so it is missing the 22 unseen-input checks |

**Use `v1.0.1-freeze`.** It is the first tag that contains the full 482-test suite.

To cut a freeze:

```bash
python -m pytest -q tests/          # must report 482 passed
git tag -a v1.0.1-freeze -m "HackKumbh 2026 submission freeze"
git push origin v1.0.1-freeze
```

A tag is only honest while the tree below it is unchanged. If anything is pushed to
`main` afterwards, the tag is stale and the next freeze takes the next patch number.
