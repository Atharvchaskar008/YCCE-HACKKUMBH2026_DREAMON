# Copy-paste prompts — one per member

Give each member **only their own block**. Each is self-contained: it points the
assistant at the right harness file and fences it into files nobody else is editing.

Repository: `https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON`
Branch to start from: `demo/dashboard-1250`

---

## Step 0 — everyone runs this first (30 seconds)

Before pasting any prompt, each member confirms the project runs on their machine:

```bash
git clone https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON.git
cd YCCE-HACKKUMBH2026_DREAMON
git checkout demo/dashboard-1250
python -m pytest -q tests/     # must report 181 passed
python server.py               # must serve on http://127.0.0.1:8765
```

**If that does not work, say so in the group immediately.** It is a setup problem,
not a coding problem, and it will eat the whole hour if you push through it alone.

---

## Member 1 — Ancient DNA & Comparative Genomics

```text
I am working on DREAMON, a conservation-genomics workbench, in this repository.
My assignment is in docs/harness/MEMBER-1-ANCIENT-GENOMICS.md. Read that file and
docs/harness/SHARED-CONTRACT.md before writing any code.

Do TASK A ONLY. Do not start Task B or C.

Task A: get one real ortholog FASTA pair for an EXTINCT species and its living
surrogate into real_data/genomics/, verified, and registered as a preset.
First choice Woolly Mammoth vs Asian Elephant; second choice Thylacine vs
Fat-tailed Dunnart. Both are named in our problem statement.

Required steps:
1. Fetch the real sequences from NCBI or Ensembl.
2. Prove they are genuine: shared.bio.translate(cds).rstrip("*") must equal the
   published protein. Follow the provenance pattern in real_data/inputdata.md and
   add a row there with the accession and coordinates.
3. Register the pair in server.py under PRESETS["genomics"], labelled "(real, NCBI)"
   with the accession in the note field.

Scope: I may only edit features/genomics/, real_data/genomics/, data/ancient/,
tests/test_genomics*.py, and the PRESETS dict in server.py. I must NOT touch
features/habitat/, features/population/, features/trophic/, features/crispr/, web/,
or shared/envelope.py. Other people are working in those right now.

Rules the code enforces: a result with no citations is refused; a gate may only say
"met" if it carries an evidence string; an unmeasured value is the string "unknown",
never 0; wall-clock timings must be marked "volatile": True; the same seed and inputs
must always give the same result.

NEVER invent an accession number or label synthetic data as real. If I cannot fetch
real sequences within 20 minutes, stop and tell me, then instead build a clearly
labelled SYNTHETIC ancient-DNA fixture derived from a real elephant sequence, with
the planted damage positions recorded in a ground_truth.json, and the word SYNTHETIC
in the filename, the FASTA header and the limitations list.

Work on a branch feat/ancient-genomics. Run python -m pytest -q tests/ before
pushing; it must still report 181 passed or better. Write commit messages in plain
natural language describing what changed and why. Do not name any AI vendor or
assistant in the repository; a pre-commit hook rejects the commit if you do.
```

---

## Member 2 — Ecological Rewilding Twin

```text
I am working on DREAMON, a conservation-genomics workbench, in this repository.
My assignment is in docs/harness/MEMBER-2-REWILDING-TWIN.md. Read that file and
docs/harness/SHARED-CONTRACT.md before writing any code.

Do TASK A ONLY. Do not start Task B or C.

Task A: build features/trophic/feature.py implementing the food chain that sets how
many predators a landscape can support:

1. Net primary productivity per grid cell using the Miami model (Lieth 1975):
   NPP_temp   = 3000 / (1 + exp(1.315 - 0.119 * T))   with T in Celsius
   NPP_precip = 3000 * (1 - exp(-0.000664 * P))       with P in mm per year
   NPP        = min(NPP_temp, NPP_precip)             g dry matter / m2 / yr
2. Herbivore biomass = NPP x transfer efficiency x habitat suitability (HSI).
   Expose the efficiency as a payload parameter with a cited default (~10%).
3. Predator carrying capacity = herbivore biomass x transfer efficiency, divided by
   what one predator needs per year.
4. Run the whole chain twice, baseline and warmed, and report the drop at each level.
5. Report the AMPLIFICATION RATIO: percent drop in predator capacity divided by
   percent drop in suitable area. This is the headline number.

Follow the module shape used by features/habitat/feature.py: a run(payload) -> dict
returning title, headline, metrics, tables, charts, citations, assumptions,
limitations, gates, handoff.

Scope: I may only create and edit features/trophic/, features/habitat/,
real_data/habitat/, data/worldclim/, data/iucn/, tests/test_trophic.py and
tests/test_habitat*.py. I must NOT touch features/genomics/, features/crispr/, web/,
or shared/envelope.py. Other people are working in those right now.

Rules the code enforces: a result with no citations is refused; a gate may only say
"met" if it carries an evidence string; an unmeasured value is the string "unknown",
never 0 - a cell nobody surveyed is NOT a cell with zero productivity; wall-clock
timings must be marked "volatile": True; same seed and inputs must give the same
result, so use numpy.random.default_rng(seed) and never datetime.now() in a
calculation.

Acceptance: a warming shock must reduce predator capacity by MORE than it reduces
suitable area. If it does not, the chain is not actually coupled - tell me.

State plainly in limitations that the Miami model is a coarse global formula and 10%
trophic transfer is a textbook rule of thumb, not a measured value for this landscape.
The output is a modelled estimate, not a census.

Work on a branch feat/rewilding-twin. Run python -m pytest -q tests/ before pushing;
it must still report 181 passed or better. Write commit messages in plain natural
language. Do not name any AI vendor or assistant in the repository; a pre-commit hook
rejects the commit if you do.
```

---

## Member 3 — Validation & the Live Stage Test

```text
I am working on DREAMON, a conservation-genomics workbench, in this repository.
My assignment is in docs/harness/MEMBER-3-VALIDATION-AND-STAGE.md. Read that file and
docs/harness/SHARED-CONTRACT.md before writing any code.

Do TASK A ONLY. Do not start Task B or C.

Context: our problem statement has a PASS/FAIL live stage test. A judge hands us an
ortholog FASTA pair we have never seen plus a +2.5 C warming shock, and watches. Every
demo we have run so far used data we chose ourselves. Nobody has rehearsed this.

Task A: build scripts/stage_rehearsal.py - one command that does exactly what the
judge will do, end to end, printing PASS or FAIL per required behaviour and exiting
non-zero on any failure:

1. Accept --fasta-a and --fasta-b for an arbitrary ortholog pair, and --delta-temp.
2. Run the genomics module; assert coding-diff extraction produced nonsynonymous and
   synonymous counts and that identity is in a sane range.
3. Run the crispr module on the surrogate locus; assert PAM sites were discovered,
   guides ranked, and the chosen multiplex set is collision-free.
4. Run the habitat module at delta_temp 2.5; assert habitat boundaries actually moved.
5. Run the population module at 50 generations; assert the rescue arm beats random
   mating on BOTH heterozygosity AND extinction probability.
6. Print a PASS/FAIL table and the wall-clock time of each stage.

Look at run_eval.py first - it already drives these modules and you should reuse its
approach rather than reimplementing it.

Then deliberately try to break it and record what happens for each of these:
a protein FASTA instead of DNA; a sequence full of N and ambiguity codes; two
sequences of very different length; an empty file; a header with no sequence; a 200kb
sequence; lowercase bases with Windows line endings and blank lines.

A clear readable error is a PASS. A Python traceback is a FAIL - fix those, because a
traceback on the projector in front of a judge is the worst outcome we can have.

Write the resulting PASS/FAIL table into EVAL_REPORT.md as a new section.

Scope: I may only edit scripts/, run_eval.py, EVAL_REPORT.md, and create new files
under tests/. I must NOT edit features/ or web/ - other people are working there. If I
find a bug in someone's module, tell me so I can pass it to them; do not fix it myself.

At the end, run the full integration check and report the result:
  python -m pytest -q tests/        (must report 181 passed or better)
  python run_eval.py --stage pipeline

Work on a branch feat/stage-validation. Write commit messages in plain natural
language. Do not name any AI vendor or assistant in the repository; a pre-commit hook
rejects the commit if you do.
```

---

## For Atharv — merge discipline

Members push branches. **You decide what merges**, and you merge nothing that has not
passed the full suite:

```bash
git fetch origin
git log --oneline origin/feat/ancient-genomics
git checkout feat/ancient-genomics && python -m pytest -q tests/
```

An unmerged branch costs nothing in a mentoring round - you can still open the file
and explain the work. A broken `main` in front of a mentor costs everything.
