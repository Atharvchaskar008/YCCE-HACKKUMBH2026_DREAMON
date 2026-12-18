# Harness — who does what in the next hour

Written 18 December 2026, 16:00 IST. Mentoring round: **17:00**.

| Who | Harness | Rubric points | The gap being closed |
|---|---|---:|---|
| **Member 1** | [Ancient DNA & Genomics](MEMBER-1-ANCIENT-GENOMICS.md) | 30 + share of 15 | **No extinct species anywhere in the pipeline** — and the problem statement is titled "endangered *and extinct*" |
| **Member 2** | [Rewilding Twin](MEMBER-2-REWILDING-TWIN.md) | 20 + share of 15 | **"Trophic/carbon modeling" is carbon only** — there is no food web |
| **Member 3** | [Validation & Stage Test](MEMBER-3-VALIDATION-AND-STAGE.md) | 15 + defends 25 and 20 | **Nobody has rehearsed the live stage test**, which is pass/fail |
| **Atharv** | UI/UX, `web/` only | 10 | `web/inspector.js` holds an interactive sequence browser that **the dashboard never imports** |

**Backend lane:** [`../BACKEND_HARNESS.md`](../BACKEND_HARNESS.md) — the prompt
series that takes the backend to 100% of the SDG-02 sheet, with the pull-request
procedure and the known fragilities.
**Every term on the sheet:** [`../BIOLOGY_GLOSSARY.md`](../BIOLOGY_GLOSSARY.md).

Everyone reads [SHARED-CONTRACT.md](SHARED-CONTRACT.md) once. It is short, and it is
the only thing you need from outside your own file.

---

## Where we actually stand

Audited against the printed problem statement, not guessed.

### The three disqualifiers — all cleared

1. **No mocked text in place of real FASTA alignment** — real Needleman-Wunsch; the
   plain-English layer is number-guarded and cannot emit a figure.
2. **Planted high-off-target guides flagged with exact mismatch coordinates** —
   11/11 recovered; the table carries `position, strand, site, PAM, mismatches,
   mismatch offsets (0-based)`.
3. **Beats random mating on heterozygosity and extinction probability** — Arm B vs
   Arm A, 5 seeds out of 5.

**We are not disqualified.** Everything below is about points, not survival.

### Scored estimate

| Criterion | Pts | Standing |
|---|---:|---|
| Authentic Comparative Genomics | 30 | Strong — real Ensembl orthologs, 98.386% vs 97.834% recovers the family tree |
| Multiplex CRISPR Off-Target Safety | 25 | Strong — 5,595 PAM sites on a real 34 kb locus, exact coordinates |
| Population Genomics & Rewilding Fidelity | 20 | **Partial — the trophic gap** |
| Algorithmic Efficiency & Benchmarks | 15 | Strong — banded 10.3x faster, 23.5x less memory, k-mer index 65x, both proven identical |
| Genome-Diff & Rewilding Command UX | 10 | **Weakest — the browser is unreachable** |

Roughly **70-78 / 100** as it stands. Members 1 and 2 target the two weakest rows;
Member 3 defends every row by proving the numbers hold on input we did not choose;
the UX fix is a re-wire of code that already exists.

### What each person is worth, honestly

| Who | If they finish task A only | If they finish A and B |
|---|---|---|
| Member 1 | Closes the extinct-species gap — the title of the problem statement | + a damage-vs-evolution figure nobody else will have |
| Member 2 | Makes the code match the claim the comment already makes | + the amplification ratio, which is the best single number in the project |
| Member 3 | **Stops us failing the stage test** | + turns "we implemented our own" from an assertion into a measurement |
| Atharv | Recovers 10 points of UX that were already built | + the maps paired with the browser, as the rubric words it |

**Member 3's task A outranks everything.** A perfect scoresheet with a failed live
demonstration scores nothing.

### Named datasets still missing

| Named on the sheet | Status |
|---|---|
| NCBI RefSeq / Zoonomia | Member 1, tasks A and C |
| WorldClim rasters | Member 2, task B |
| IUCN Red List | Member 2, task C |
| GBIF occurrences | **Already done** — 2,117 real tiger records |

---

## The one rule that matters more than the points

**Never label synthetic data as real, and never invent an accession number.**

Synthetic data with planted truth is not a weakness — it is how we prove accuracy
(12/12 variants, 11/11 off-targets recovered at exact coordinates). Real data proves
the tool works on the world; synthetic data proves it is correct. Say it in that
order and it is a methodology strength.

A fabricated accession is the single mistake that ends the project, because a judge
who finds one stops believing everything else you said.
