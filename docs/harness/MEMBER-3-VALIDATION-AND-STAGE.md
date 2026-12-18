# Member 3 — Validation, Benchmarks & the Live Stage Test

**Your rubric points: 15 (Algorithmic Efficiency & Benchmarks), plus you defend the
25 on CRISPR and the 20 on population by proving they agree with reference tools.**

**And you own the one thing that is pass/fail on stage.**

Read [SHARED-CONTRACT.md](SHARED-CONTRACT.md) once, then work only from this file.
Written 18 December 2026, 16:05 IST. Round at **17:00**. You have **under an hour.**

---

## 1. Why you exist — read this part properly

Members 1 and 2 are adding capability. **You are the reason anyone believes it.**

Open the problem statement and find the box headed **Live stage test**:

> **Unseen input.** Live upload of an unseen ortholog FASTA pair and a +2.5 degrees C
> warming shock inside the rewilding simulator to verify coding-diff extraction,
> collision-free gRNA ranking, and updated habitat boundaries.
>
> **Pass / fail.** Real FASTA alignment and PAM/off-target scanning flag planted
> high-off-target guides with exact mismatch coordinates, and the rescue simulation
> proves higher heterozygosity and lower extinction probability than random mating
> across 50 generations.

**Nobody currently owns rehearsing that.** A judge will hand us a FASTA file we have
never seen and watch. Every demo we have run so far used data we chose ourselves.
That is the difference between "it works" and "we know it works."

**If the stage test fails, nothing else on the scoresheet matters.** That is your
job before anything else on this page.

## 2. Your tasks, in strict priority order

> **Task A is not optional and nothing else starts until it is done.**

---

### Task A — Rehearse the live stage test with genuinely unseen input *(25 minutes)*

Build `scripts/stage_rehearsal.py`: one command that does exactly what the judge
will do, end to end, and prints PASS or FAIL for each required behaviour.

**The crucial discipline: the input must be one you did not choose.** If you pick
the sequence, you are testing the happy path. Get a pair from someone else — ask
Member 1 to hand you an ortholog pair without telling you which species, or pull an
arbitrary gene you have never run. **Do not look at it before the first run.**

The script must, in one pass:

1. Accept `--fasta-a` and `--fasta-b` for an arbitrary ortholog pair.
2. Run **genomics** -> assert coding-diff extraction produced nonsynonymous and
   synonymous counts, and that identity is in a sane range.
3. Run **CRISPR** on the surrogate locus -> assert PAM discovery returned sites,
   guides were ranked, and the chosen multiplex set is collision-free.
4. Run **habitat** at `--delta-temp 2.5` -> assert habitat boundaries actually moved.
5. Run **population** at 50 generations -> assert the rescue arm beats random
   mating on **both** heterozygosity **and** extinction probability.
6. Print a PASS/FAIL table and exit non-zero on any failure.

**Then break it on purpose.** Feed it, and record what happens:

| Hostile input | What must happen |
|---|---|
| A protein FASTA instead of DNA | Clear error naming the problem, not a traceback |
| A sequence with `N` runs and ambiguity codes | Handled, counted, reported — not silently treated as mismatches |
| Two sequences of very different length | Aligns or refuses with a readable reason |
| An empty file / a single header with no sequence | Readable error |
| A 200 kb sequence | Either completes, or refuses with the cap stated |
| Lowercase bases, Windows line endings, blank lines | Parsed correctly |

**Every one of those is a question a judge can ask by dragging in a file.** A clear
refusal is a pass. A Python traceback on the projector is a fail.

**Acceptance:** `python scripts/stage_rehearsal.py --fasta-a X --fasta-b Y` runs
clean on a pair you had never seen, and every hostile input above gives a readable
message rather than a crash. Write down the timings — the judge's slot is short.

---

### Task B — Cross-validate against the tools the examiner named *(20 minutes)*

The sheet's **Recommended Stack** names: *minimap2 / MAFFT, Cas-OFFinder, Doench
on-target scoring SVM, msprime / Python Wright-Fisher simulator*.

We implemented our own versions of all of these. That is a defensible choice —
zero dependencies, runs offline, we can show every weight — **but right now it is an
assertion.** Turn it into a measurement.

**Pick the two you can actually do in the time.** In order of value:

1. **msprime vs our Wright-Fisher population model.** `pip install msprime`. Simulate
   a neutral population of the same size under the same parameters and compare the
   expected heterozygosity decay. Our `He(t) = He(0) * (1 - 1/(2Ne))^t` should track
   it closely. **Report the agreement as a number.**

2. **Cas-OFFinder or a brute-force reference vs our pigeonhole seed index.** We already
   prove our index returns an identical hit set to exhaustive scan (65x faster). Extend
   it: if you can install Cas-OFFinder, compare hit sets directly. If not, strengthen
   the exhaustive comparison to cover more guides and more mismatch budgets.

3. **MAFFT or Biopython pairwise vs our banded Needleman-Wunsch.** We prove banded ==
   naive internally. Comparing against an independent implementation is stronger.

**How to report it, and this matters:**

> "Our k-mer indexed scan returns an **identical** hit set to exhaustive search, 65x
> faster. Our heterozygosity decay tracks msprime to within X%."

**If a comparison disagrees, that is a finding, not a failure — report it.** A
disagreement you found and explained is worth more than an agreement you assumed.
Burying it is the only wrong answer.

**If a package will not install, stop and say so in the group.** Do not burn 20
minutes on pip. Write up what you could not verify under "Honest gaps" — an
explicitly unverified claim is far better than a quietly unverified one.

---

### Task C — Finish EVAL_REPORT.md as a named deliverable *(10 minutes)*

`EVAL_REPORT.md` is **a required output on the sheet**, not a nice-to-have. It must
carry three things by name:

1. **Real sequence computation evidence** — the real Ensembl runs, with accessions
2. **Off-target specificity audit** — planted sites recovered, at exact coordinates
3. **The genetic-diversity benchmark vs random mating** — the mandatory pass/fail

Sections 1-7 already exist. Your job:

- Fold in **Task A's stage-rehearsal results**, including the hostile-input table.
  That table is evidence of robustness and nobody else will have one.
- Fold in **Task B's cross-validation numbers**.
- Add whatever Members 1 and 2 land, with their numbers, as they land them.
- **Keep section 6, "Honest gaps", and extend it.** Do not quietly delete a gap
  because someone closed it halfway. That section is the reason the rest is credible.

**Acceptance:** a judge reading only `EVAL_REPORT.md` can see every claim we make
and the measurement behind it, including what we could not verify.

---

## 3. What you must not do

- Do not edit `features/genomics/` or `features/constraint/` — Member 1.
- Do not edit `features/habitat/`, `features/trophic/` — Member 2.
- Do not edit `web/` — Atharv.
- **You own:** `scripts/`, `run_eval.py`, `EVAL_REPORT.md`, `tests/` (you may add
  test files anywhere; coordinate before editing someone else's existing test file).
- Do not break the 181 passing tests. You are the person who will notice first if
  someone else does — **tell them, do not fix their module yourself.**

## 4. You are also the integration check

You are the only person running the whole thing end to end. In the last fifteen
minutes before the round:

```bash
python -m pytest -q tests/          # all green?
python run_eval.py --stage pipeline # coupled run still works?
python scripts/benchmark.py         # benchmarks still reproduce?
python server.py                    # dashboard loads, every tab renders?
```

If Member 1 or Member 2 pushes something that breaks the suite, **say so in the
group immediately.** A red suite found at 16:55 is recoverable. One found by a judge
is not.

## 5. How to show it in the round

Your line is the one that makes the other two credible:

> *"We did not only test it on data we chose. We rehearsed the stage test with an
> ortholog pair the person running it had never seen, and we tried to break it —
> protein instead of DNA, ambiguity codes, mismatched lengths, an empty file. Every
> one gives a readable refusal rather than a crash. And where we wrote our own
> implementation instead of using the named tool, we measured the agreement rather
> than assuming it."*

Then show the hostile-input table and the cross-validation numbers.

**The strongest thing you can say in the whole round is a limitation you found
yourselves, stated before anyone asks.** That is what you own.
