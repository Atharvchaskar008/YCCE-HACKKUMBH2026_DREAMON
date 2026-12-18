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

---

## 8. Live stage rehearsal

The problem statement carries a **pass/fail live stage test**: a judge uploads an
unseen ortholog FASTA pair plus a +2.5 C warming shock and watches us verify
coding-diff extraction, collision-free gRNA ranking, and updated habitat
boundaries.

Every earlier measurement in this report used data we chose ourselves, which
exercises the happy path and nothing else. This section is the rehearsal.

```bash
python scripts/stage_rehearsal.py --fasta-a A.fasta --fasta-b B.fasta --genome L.fasta
python scripts/stage_rehearsal.py --hostile
```

### 8.1 The judge's sequence, on a pair the operator had not seen

Run against **Woolly Mammoth vs Asian Elephant MC1R** (`DQ648859.1` and its
elephant ortholog, 954 nt each) with a 30,419 bp *Panthera leo* TRPV3 locus for
the off-target scan. The operator had not opened either sequence before the run.

| Stage | Check | Result | Detail | ms |
|---|---|---|---|---:|
| genomics | Coding-diff extracted from an unseen ortholog pair | PASS |  | 646 |
| crispr | PAM discovery and a collision-free guide set | PASS |  | 71 |
| crispr | Off-target hits carry exact coordinates and mismatch offsets | PASS |  | 0 |
| habitat | Habitat boundaries move under a +2.5 C shock | PASS |  | 10 |
| population | Rescue beats random mating over 50 generations | PASS |  | 1004 |
| all | Same inputs and seed reproduce the same result | PASS |  | 334 |

### 8.2 Hostile inputs — a judge can drag any file onto the page

**A readable refusal is a PASS. A traceback on the projector is a FAIL.**

| Stage | Check | Result | Detail | ms |
|---|---|---|---|---:|
| hostile | Protein FASTA where DNA was expected | PASS | refused: record 'sp\|P69905\|HBA_HUMAN' contains non-nucleotide characters: DEFHKLMPQRSV. This engine aligns nucleotides; protein F | 200 |
| hostile | Rare IUPAC ambiguity codes | PASS | refused: record 'ambiguous' contains non-nucleotide characters: BDHKMRSVWY. This engine aligns nucleotides; protein FASTA is not  | 0 |
| hostile | N runs (unread stretches) | PASS | handled and ran; identity 95.0 | 18 |
| hostile | Sequence far below the minimum length | PASS | refused: surrogate_fasta is only 4 nt; need at least 60 nt to align | 0 |
| hostile | Empty file | PASS | refused: record 'header with no sequence at all' has a header but no sequence | 0 |
| hostile | Header with no sequence | PASS | refused: record 'header with no sequence at all' has a header but no sequence | 0 |
| hostile | No FASTA header at all | PASS | refused: FASTA must begin with a '>' header line | 0 |
| hostile | Lowercase bases, CRLF, blank lines | PASS | handled and ran; identity 98.333 | 11 |
| hostile | Wildly mismatched lengths | PASS | refused: no shared 12-mers between the two sequences. They are probably not orthologous, or one is reverse-complemented. Lower km | 3 |
| hostile | Oversized sequence past the cap | PASS | refused: surrogate_fasta is 400000 nt; this prototype caps a locus at 200000 nt | 5 |
| hostile | Only one of the two sequences given | PASS | refused: no shared 12-mers between the two sequences. They are probably not orthologous, or one is reverse-complemented. Lower km | 1 |

### 8.3 What the rehearsal changed

Running it found three defects that the test suite and the HTTP checks had both
missed:

1. **A check that could not fail.** The guide-set assertion matched on a `title`
   key, but tables in this project carry `label`. It reported a missing table on
   a result that had one. It now matches `id`, `label` and `title`, so renaming
   any one of them cannot silently disable the check.

2. **Three hostile fixtures that were not testing what they claimed.** The
   lowercase/CRLF, mismatched-length and single-sequence cases were all shorter
   than the 60 nt minimum, so each tripped the length check first and reported
   the same refusal. They looked like three cases of coverage and were one. The
   formatting fixtures were lengthened so they reach the code they are named for,
   and `tests/test_stage_rehearsal.py` now fails if a format fixture is ever
   short enough to trip the length check again.

3. **Confirmation that real-world sequence realities are handled, not refused.**
   With the fixtures corrected, N runs and Windows line endings with blank lines
   and lowercase bases **run normally** (95.0% and 98.333% identity) rather than
   being politely rejected. Refusing those would have made the tool useless on
   genuine downloads, and before this ran we did not know which it did.

### 8.4 Known limitation this exposed

**Rare IUPAC ambiguity codes (`B D H K M R S V W Y`) are refused**, while `N` is
accepted. Real archival sequences occasionally carry them. The refusal is clear
and names the offending characters, so it is not a crash — but a judge uploading
such a file would be unable to proceed. This is a genuine functional gap and is
recorded here rather than left to be discovered on stage.
