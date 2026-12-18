# Backend harness — bring DREAMON to 100% of the SDG-02 sheet

**For the engineer taking the backend.** Everything here is scoped so that no
existing feature changes behaviour. Read §0 and §1 before writing any code.

Repository: `https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON`
Base branch: `main` · Live: https://dreamon-green.vercel.app
Current state: **267 tests passing**, 8 registered modules, 4 scientific gates.

---

## 0. The three rules that protect the existing build

The backend is load-bearing for a live demo and for three other people working
in parallel. These are not style preferences.

### Rule 1 — Add, never alter

Every task below is **additive**. If a task seems to require changing the
behaviour of an existing module, you have misread it: stop and ask. The
acceptance test for every task includes *"the 267 existing tests still pass"*.

What you may never change without the repository owner agreeing first:

| File | Why |
|---|---|
| `shared/envelope.py` | the result contract every module and both front doors depend on |
| `server.py` routing and `FEATURES` | adding a key is fine; changing an existing one is not |
| `mcp_server.py` | a test asserts every registered module has a matching MCP tool |
| `web/**` | three people are working there on separate branches |
| any existing `features/*/feature.py` `run()` **signature or output keys** | the dashboard, the CLI and MCP all read them |

**You may** add new files, add new metrics/citations/tables to an existing
result, add new payload parameters **with safe defaults**, and add tests.

### Two things that are completely off limits

**1. The interface.** Do not touch anything under `web/`, not one line, not even
to display something you added. Three people are working there on their own
branches and the owner has asked for it to be left alone. If your work produces
a figure that belongs on screen, **put it in the result envelope and say so in
your pull request** — somebody in the UI lane will surface it. A backend change
that is invisible today is still correct; a backend change that silently
repaints the dashboard is not.

**2. How the project is tested.** Run the suite exactly as it runs today:

```bash
python -m pytest -q tests/
```

Do not add a CI workflow, a `pytest.ini`, a `conftest.py`, a coverage tool, a
test runner, markers, fixtures in a shared file, or a reorganisation of
`tests/`. Do not rename or move an existing test file. **Add new test files
beside the existing ones and leave everything else where it is.** The owner is
running this suite by hand many times a day before a judged demonstration, and
a changed invocation or a new config file that alters collection is exactly the
kind of surprise that costs an hour at the wrong moment.

If a test you did not write starts failing, **that is a signal about your
change** — report it, do not skip it, mark it, or delete it.

### Rule 2 — A new payload parameter must default to today's behaviour

```python
# RIGHT - an existing run is unchanged
min_identity = _num(payload, "min_identity", 0.0, 0.0, 100.0)

# WRONG - every existing run and every saved digest changes
min_identity = _num(payload, "min_identity", 85.0, 0.0, 100.0)
```

Changing a default changes `inputs_digest` for every stored run and breaks
reproducibility against the 74 bundled analyses. If a task needs a non-zero
default, it is a new module, not a change to an old one.

### Rule 3 — The five contract rules are enforced in code

1. A result with **no citations** is refused (`uncited_result`).
2. A gate may only say `"met"` if `evidence` is a non-empty string naming the
   measurement that proves it. `validate_gates()` raises otherwise.
3. **Unknown is never zero.** An unmeasured value is the string `"unknown"`.
4. Wall-clock timings carry `"volatile": True`. Anything else must be identical
   between two runs with the same seed.
5. **Same seed + same inputs = same result.** Use
   `numpy.random.default_rng(seed)`. Never `datetime.now()` inside a calculation.

---

## 1. What the judge meant by "inclusive and exclusive parameters"

This is the first task, and it is worth understanding properly because it is a
real scientific concept, not jargon.

### The plain meaning

In any scientific analysis you must state, **before you look at the answer**,
which data you will let in and which you will leave out. Those are your
**inclusion criteria** and **exclusion criteria**. Clinical trials publish them.
Systematic reviews publish them. Conservation breeding programmes publish them.

The reason is simple: if you decide what to exclude *after* seeing the result,
you can make almost any conclusion appear. Declaring the filter in advance is
what separates a measurement from a story.

### Why DREAMON was marked down on it

**The criteria already exist in our code — but they are invisible.** They are
hardcoded constants buried in functions, and the result does not report them.

| Where | What is silently included or excluded today |
|---|---|
| `features/genomics` | sequences under 60 nt refused; over 200,000 nt refused; rare IUPAC codes refused; a pair with no shared 12-mers refused |
| `features/crispr` | a guide with any off-target at ≤2 mismatches is forced to HIGH and dropped from the multiplex set |
| `features/habitat` | cells below the suitability threshold excluded from area; unsurveyed cells excluded from **every** total |
| `features/population` | pairings above a kinship ceiling are not formed |

A judge reading a result cannot see any of that. **They cannot tell what was
thrown away.** That is the gap.

### What to build (Task A)

An **eligibility layer**: every module declares its inclusion and exclusion
criteria as data, applies them, and reports what each one removed.

```python
{
  "eligibility": {
    "included": [
      {"id": "INC-1", "rule": "Coding sequence length between 60 and 200,000 nt",
       "reason": "Below 60 nt there are too few anchors to align; above the cap "
                 "the banded matrix exceeds the prototype's memory budget.",
       "passed": 2, "failed": 0},
      {"id": "INC-2", "rule": "At least one shared 12-mer between the pair",
       "reason": "Without a shared seed the sequences are probably not "
                 "orthologous, or one is reverse-complemented.",
       "passed": 2, "failed": 0}
    ],
    "excluded": [
      {"id": "EXC-1", "rule": "Ambiguous base fraction above 5%",
       "reason": "A column that is mostly unread cannot support a variant call.",
       "removed": 14, "unit": "columns"},
      {"id": "EXC-2", "rule": "Synonymous substitutions",
       "reason": "They do not change the protein, so they are neutral drift "
                 "rather than functional difference. Counted separately, not "
                 "discarded.", "removed": 9, "unit": "codons"}
    ],
    "declared_before_run": True
  }
}
```

**Non-negotiable detail:** a count of what was excluded must appear in the
result. "We excluded 14 columns" is auditable. "We excluded low-quality data"
is not.

This single feature earns points in the **30-point Authentic Comparative
Genomics** row, because *"functional variant prioritization over neutral
evolutionary noise"* **is** an inclusion/exclusion decision — and right now we
make it without declaring it.

---

## 2. Gap audit — what the sheet asks for and we do not have

Audited against the printed sheet, not from memory.

### Already done — do not rebuild

| Sheet requirement | Where |
|---|---|
| Real orthologous FASTA pairs | `real_data/genomics/` — tiger, lion, cat (TRPV3); mammoth, Asian elephant (MC1R) |
| PAM scanning, SpCas9 NGG | `features/crispr` — 5,595 sites on a real 34 kb locus |
| Off-targets with **exact mismatch coordinates** | `CR-T2` carries position, strand, site, PAM, mismatches, offsets |
| 12-founder bottleneck, 50–100 generations, He and F | `features/population` — four arms |
| Beats random mating on He **and** extinction | Arm B vs Arm A, 5 seeds of 5 |
| +2.5 °C warming shock | `features/habitat` |
| Trophic / carbon modelling | `features/trophic` — Miami NPP → prey → predator |
| GBIF, WorldClim, IUCN | `real_data/habitat/`, `data/iucn/` |
| EVAL_REPORT.md | 8 sections, including a live stage rehearsal |
| Interactive sequence browser + habitat maps | Genome Browser view, habitat grids |

### Missing — these are your tasks

| # | Sheet requirement | Status | Task |
|---|---|---|---|
| 1 | **Inclusion / exclusion criteria** declared and reported | invisible | **A** |
| 2 | **Zoonomia** 240-mammal conservation tracks | 3-felid local proxy only | **B** |
| 3 | Named species: **Cheetah, Red Wolf, Thylacine, Fat-tailed Dunnart** | absent | **C** |
| 4 | **msprime / SLiM** cross-validation of the Wright–Fisher model | absent | **D** |
| 5 | **Doench on-target scoring** (we ship a declared-weight restatement) | approximate | **E** |
| 6 | **Biopython / MAFFT** independent alignment check | absent | **F** |
| 7 | **Cas-OFFinder** independent off-target check | exhaustive-scan check only | **F** |

---

## 3. The prompt series

Give your assistant **one prompt at a time, in order**. Each ends with a
committed, pushed, green branch. Do not start the next until the previous is
merged, or you will collide with the other branches.

Every prompt assumes this preamble, so paste it above each one:

```text
Repository: DREAMON, a conservation-genomics workbench. Read
docs/BACKEND_HARNESS.md sections 0 and 1 before writing any code.

HARD RULES, in order of importance:
1. Do not change the behaviour of any existing module. Every task is additive.
   If the task appears to require changing existing behaviour, stop and say so.
2. Any new payload parameter must default to today's behaviour, because a
   changed default alters inputs_digest for every stored run and breaks
   reproducibility against the 74 bundled analyses.
3. Do not edit shared/envelope.py, server.py routing, mcp_server.py, or
   anything under web/. You may add a key to the FEATURES dict and add new
   files.
4. The result contract is enforced in code: a result with no citations is
   refused; a gate may only claim "met" with a non-empty evidence string; an
   unmeasured value is the string "unknown" and never 0; wall-clock timings
   carry "volatile": True; the same seed and inputs must give the same result,
   so use numpy.random.default_rng(seed) and never datetime.now() in a
   calculation.
5. Run `python -m pytest -q tests/` before pushing. It currently reports 267
   passed. If your change lowers that, fix it before pushing - do not skip or
   delete a failing test.
6. Do not name any AI vendor or assistant anywhere in the repository; a
   pre-commit hook rejects the commit.
7. Do not touch anything under web/ - not one line. If your work produces a
   figure that belongs on screen, put it in the result envelope and say so in
   the pull request; somebody else will surface it.
8. Do not change how the project is tested. Run `python -m pytest -q tests/`
   exactly as it runs today. Do not add a CI workflow, pytest.ini, conftest.py,
   coverage tooling, markers, or any reorganisation of tests/. Add new test
   files beside the existing ones. If a test you did not write starts failing,
   report it - never skip, mark or delete it.

Work on the branch named in the task. Commit in plain natural language
describing what changed and why. Open a pull request against main using the
template in section 4.
```

---

### Prompt A — Declare the eligibility criteria *(branch `feat/eligibility`)*

```text
TASK A. Add an eligibility layer that makes every module's inclusion and
exclusion criteria visible in its result.

Background: a judge marked us down because our filters are real but invisible.
features/genomics refuses sequences under 60 nt, over 200,000 nt, carrying rare
IUPAC codes, or sharing no 12-mer; features/crispr forces any guide with an
off-target at 2 or fewer mismatches to HIGH and drops it from the multiplex
set; features/habitat excludes cells below the suitability threshold from area
and excludes unsurveyed cells from every total. None of that is reported.

1. Create shared/eligibility.py with:

     class Criteria:
         def include(self, cid, rule, reason) -> None
         def exclude(self, cid, rule, reason, unit) -> None
         def record(self, cid, passed=0, failed=0, removed=0) -> None
         def report(self) -> dict

   report() returns {"included": [...], "excluded": [...],
   "declared_before_run": True}. Each entry carries its id, the rule in one
   sentence, the SCIENTIFIC REASON for it in one or two sentences, and the
   count it admitted or removed. A criterion that removed nothing still appears
   with a count of 0 - silence is not the same as nothing being filtered.

2. Wire it into features/genomics, features/crispr, features/habitat and
   features/population. Declare the criteria at the TOP of run(), before any
   computation, then record counts as you filter. Add the report under a new
   "eligibility" key in the returned dict and add one citation per criterion so
   it is traceable.

3. Add tests/test_eligibility.py asserting: every registered module returns an
   eligibility report; every criterion carries a non-empty reason; the counts
   reconcile with the metrics already reported (for genomics, excluded
   synonymous codons must equal GN-M6); a criterion that filtered nothing is
   still listed; and declaring a criterion after filtering raises.

4. Do NOT change any existing metric, gate or limitation. The eligibility key
   is additive. Confirm the 267 tests still pass.
```

---

### Prompt B — Evolutionary constraint from a real alignment *(branch `feat/zoonomia-constraint`)*

```text
TASK B. Replace the local 3-felid constraint proxy with a real comparative
conservation track, keeping the proxy as the offline fallback.

Background: the sheet names the Zoonomia Project (240-mammal comparative
alignment and conservation tracks). The 30-point rubric row rewards
"functional variant prioritization over neutral evolutionary noise", and a
conservation score is the principled way to do that. features/constraint
currently scores a codon by whether it varies across the three felid sequences
we hold locally, which is defensible but thin.

1. Fetch per-base conservation scores (phyloP or phastCons from the Zoonomia /
   241-mammal alignment) for the loci in real_data/genomics/, and cache them
   under real_data/constraint/ as a small indexed file keyed by coordinate.
   Record provenance in real_data/inputdata.md exactly as the existing rows do:
   source, version, coordinates, and how to re-fetch.

2. Extend features/constraint to prefer the cached real track when the locus is
   covered and fall back to the existing 3-felid proxy when it is not. The
   result must SAY WHICH ONE IT USED, in a citation and in the metric note.
   Never silently substitute one for the other.

3. If you cannot fetch the real track, STOP and tell me. Do not invent scores
   and do not label the proxy as Zoonomia. Ship the proxy clearly named as a
   local proxy, which is what it already is.

4. Add tests that the real track and the proxy produce the same SHAPE of output,
   that the source is reported, and that a locus with no coverage falls back
   rather than erroring. Confirm the 267 tests still pass.
```

---

### Prompt C — The remaining named species *(branch `feat/named-species`)*

```text
TASK C. Add real orthologous pairs for the species the sheet names that we do
not yet carry: Cheetah, Red Wolf, Thylacine and Fat-tailed Dunnart.

We already have tiger/lion/cat on TRPV3 and mammoth/Asian elephant on MC1R.

For each new pair:
1. Fetch real coding sequences from NCBI RefSeq or Ensembl for the endangered
   or extinct species and its closest living relative. Thylacine pairs with
   Fat-tailed Dunnart; Cheetah pairs with domestic cat; Red Wolf pairs with
   coyote or grey wolf.
2. PROVE each sequence is genuine the way the existing ones are: translate the
   coding sequence and assert it matches the published protein exactly -
   shared.bio.translate(cds).rstrip("*") == published_protein. Record the
   accession, coordinates and the parity result in real_data/inputdata.md.
3. Register each pair in server.py PRESETS["genomics"], labelled "(real, NCBI)"
   with the accession in the note field.
4. Add a test per pair asserting the file exists, parses as FASTA, and passes
   protein parity.

NEVER invent an accession number. If a species has no usable annotated
ortholog, say so and skip it - a missing pair is a gap, a fabricated accession
ends the project. Confirm the 267 tests still pass and
tests/test_presets.py stays green, since it checks that every preset points at
a field the panel actually exposes.
```

---

### Prompt D — Cross-validate the population model *(branch `feat/msprime-validation`)*

```text
TASK D. Validate our Wright-Fisher simulator against an independent
implementation.

Background: the sheet names msprime and SLiM. We wrote our own simulator, which
is defensible - zero dependencies, runs offline - but right now that is an
assertion rather than a measurement.

1. Add msprime as an OPTIONAL dependency (requirements-dev.txt, not
   requirements.txt - the production deployment must stay dependency-light).
2. Add scripts/validate_population.py which simulates a neutral population of
   the same effective size under the same parameters in msprime and compares
   expected heterozygosity decay against ours. Our model uses
   He(t) = He(0) * (1 - 1/(2Ne))^t; report the agreement as a percentage, not
   as a pass/fail.
3. Write the comparison into EVAL_REPORT.md as a new subsection, including the
   disagreement if there is one. A disagreement you found and explained is
   worth more than an agreement you assumed - do not tune our model to match.
4. If msprime will not install, stop after ten minutes and record under
   EVAL_REPORT's honest-gaps section that the cross-validation was attempted
   and why it could not be completed. An explicitly unverified claim is far
   better than a quietly unverified one.

Do not change features/population. This task only measures it. Confirm the 267
tests still pass.
```

---

### Prompt E — Honest on-target scoring *(branch `feat/doench-scoring`)*

```text
TASK E. Make the on-target score either genuinely Doench or honestly named.

Background: the sheet names "Doench on-target scoring". features/crispr ships a
declared-weight restatement of the published FORM, with every weight visible,
labelled "Doench-STYLE". That labelling is honest and must not be loosened.

Option 1 (preferred): implement the published Rule Set 2 coefficients, cite the
paper, and report both our restatement and the published model side by side so
a reader can see how far apart they are.

Option 2: keep the restatement, and strengthen the honesty - state in the
result's limitations exactly which published model it approximates, that it is
not calibrated to experimental cutting efficiency, and what would be needed to
calibrate it (published GUIDE-seq or CIRCLE-seq assays).

Whichever you choose, do NOT rename the existing metric or change its value
without reporting both. A judge who sees the score move between demos will ask
why, and "we made it more accurate" is not an answer unless you can show both
numbers.

Add a test asserting the scoring function's name in the citation matches what
it actually implements. Confirm the 267 tests still pass.
```

---

### Prompt F — Independent alignment and off-target checks *(branch `feat/reference-crosscheck`)*

```text
TASK F. Check our aligner and our off-target index against independent
implementations.

Background: the sheet names Biopython, MAFFT and Cas-OFFinder. We prove our
banded Needleman-Wunsch returns an identical result to our own naive full
matrix, and that our pigeonhole seed index returns an identical hit set to our
own exhaustive scan. Both are internal consistency checks. An external one is
stronger.

1. Add biopython to requirements-dev.txt only.
2. Add scripts/crosscheck_alignment.py comparing our banded alignment against
   Bio.Align.PairwiseAligner on the real ortholog pairs: report identity,
   substitution and gap counts from both, and the difference.
3. If Cas-OFFinder can be installed, compare its hit set against ours on the
   real 34 kb locus. If not, extend the existing exhaustive comparison to more
   guides and a higher mismatch budget and say that is what you did.
4. Write both results into EVAL_REPORT.md. Report any disagreement with its
   likely cause (gap penalties and end-gap handling differ between aligners,
   and that is a real explanation rather than an excuse).

Do not change features/genomics or features/crispr. This task only measures
them. Confirm the 267 tests still pass.
```

---

## 4. Pull request procedure

Four people are working in parallel. This procedure exists because two of us
have already duplicated each other's work by not checking the remote first.

### Before you start a task

```bash
git fetch origin
git log --oneline origin/main -8        # has someone already done this?
git branch -a                           # is there already a branch for it?
git checkout main && git pull --ff-only origin main
git checkout -b feat/<task-name>
python -m pytest -q tests/              # must report 267 passed BEFORE you start
```

**If the suite is already failing before you touch anything, say so in the
group and stop.** Do not build on a red tree - you will be blamed for the
failure.

### Before you push

```bash
python -m pytest -q tests/              # 267 or more, never fewer
python run_eval.py --stage pipeline     # the coupled chain still runs
python server.py                        # the dashboard still loads
```

### The pull request

Base `main`, head your branch. Body must contain:

```markdown
## What this adds
One paragraph in plain words.

## What it does NOT change
List the modules you did not touch. Be specific.

## Sheet requirement
Which line of the SDG-02 sheet this satisfies, quoted.

## Verification
- Tests: N passed (was 267)
- New tests: which file, what they assert
- `run_eval.py --stage pipeline`: still runs
- Any number that changed in an existing result, and why

## Honest gaps
Anything you could not verify, and what would be needed to verify it.
```

### Branch coordination

| Lane | Branch prefix | Owns |
|---|---|---|
| **Backend (you)** | `feat/` | `features/`, `shared/`, `scripts/`, `tests/`, `real_data/`, `data/` |
| UI | `ui/` | `web/` only |
| Field interface | `field/` | a new directory, to be named |
| Owner | any | merge authority |

**You never touch `web/`. The UI lanes never touch `features/`.** If a task
seems to need both, split it into two PRs and say so.

### Merge order when several are open

Smallest diff first, suite between each, never two at once. If a merge
conflicts, resolve it **in your branch** by merging `main` into it, so the pull
request arrives clean rather than asking the owner to resolve it in the GitHub
interface.

---

## 5. Regression tests to add alongside any change

The backend is fragile in specific, known ways. Every task should leave behind
at least one test from this list.

| Risk | Test to add |
|---|---|
| A changed default silently alters every stored run | Assert `inputs_digest` for a fixed payload matches a hardcoded expected value |
| A new filter quietly drops real data | Assert the excluded count reconciles with a metric already reported |
| An unmeasured value reported as 0 | Assert the key is the string `"unknown"`, not `0`, when input is absent |
| Non-determinism creeping in | Run twice with one seed, assert every non-volatile metric is identical |
| A gate claiming `met` without proof | Assert `evidence` is non-empty whenever `state == "met"` |
| A module registered with no MCP tool | `tests/test_mcp.py` already covers this — keep it green |
| A preset pointing at a field no panel exposes | `tests/test_presets.py` already covers this — keep it green |
| A hostile upload crashing the page | Add the case to `scripts/stage_rehearsal.py --hostile` |

### The test that matters most

```bash
python scripts/stage_rehearsal.py --fasta-a A.fasta --fasta-b B.fasta --genome L.fasta
python scripts/stage_rehearsal.py --hostile
```

The sheet's **Live stage test is pass/fail**: a judge uploads an unseen
ortholog pair and a +2.5 °C shock and watches. **Run that rehearsal after every
merge.** A readable refusal is a pass; a traceback on the projector is a fail,
and is the worst outcome available to us.

---

## 6. Known fragilities — read before you debug something strange

These have each already cost hours.

1. **The serverless host does not reliably import `api/index.py`** as the module
   serving a request. Anything that must happen on the hosted copy belongs in
   `server.py` itself, gated behind `_is_serverless()`. This has broken the run
   directory once and the bundled history once.

2. **`styles.css` loads before `theme.css` for a reason.** The older sheet
   declares its own `:root` palette and heading face; if the order is swapped
   the accent reverts to the previous teal and every heading renders serif,
   while the page still returns HTTP 200. Do not "tidy" the order.

3. **Port 8765 contention.** A dev server left running makes
   `tests/test_integration.py` fail in ways that look like real defects. Kill it
   before a full run.

4. **The full suite takes 2–4 minutes.** It is not hanging.

5. **Rare IUPAC codes (`B D H K M R S V W Y`) are refused while `N` is
   accepted.** A judge uploading an archival sequence carrying them cannot
   proceed. This is a genuine functional gap, recorded in `EVAL_REPORT.md`, and
   Task A is the right place to make the criterion visible rather than silent.

6. **The trophic amplification ratio is 0.9575**, below 1. Plant production
   falls faster than area, but prey-limited capacity falls slightly slower,
   because the cells lost are the low-productivity ones. **Do not "fix" this** —
   it is what the model says on this landscape. Do not let anybody pitch it as
   amplification.

---

## 7. Definition of done

The backend is 100% of the sheet when all of these hold:

- [ ] Every module declares its inclusion and exclusion criteria, with the
      scientific reason and the count each removed (Task A)
- [ ] The constraint score cites a real comparative track, or says plainly that
      it is a local proxy (Task B)
- [ ] Every species the sheet names has a real ortholog pair with protein
      parity, or a recorded reason why not (Task C)
- [ ] The population model's agreement with an independent simulator is
      measured and reported, disagreement included (Task D)
- [ ] The on-target score either implements the published model or states
      precisely what it approximates and what calibration would require (Task E)
- [ ] Our aligner and off-target index are compared against independent
      implementations, with any disagreement explained (Task F)
- [ ] `python -m pytest -q tests/` reports **at least 267 passed**
- [ ] `scripts/stage_rehearsal.py` passes on a pair nobody on the team chose,
      and every hostile input gives a readable refusal rather than a traceback
- [ ] `EVAL_REPORT.md` carries every new number, **and every gap you could not
      close**

That last line is not a formality. A judge trusts a report that names its own
limits far more than one that does not, and the honest-gaps section is the
reason the rest of this report is believed.
