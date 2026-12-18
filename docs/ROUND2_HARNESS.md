# Round 2 harness — every prompt, in order

Research behind these decisions: [`ROUND2_PLAN.md`](ROUND2_PLAN.md).
Backend rules that still apply: [`BACKEND_HARNESS.md`](BACKEND_HARNESS.md).

**Current baseline: 320 tests passing.** Never push below it.

---

## THE MASTER PROMPT — paste this first, once

```text
You are working on DREAMON, a conservation-genomics workbench, at
https://github.com/Atharvchaskar008/YCCE-HACKKUMBH2026_DREAMON

Read these three files before writing any code:
  docs/ROUND2_HARNESS.md   - your tasks, as numbered prompts
  docs/ROUND2_PLAN.md      - why each task exists and the science behind it
  docs/BACKEND_HARNESS.md  - sections 0 and 1, the rules that protect the build

Then work through the prompts in docs/ROUND2_HARNESS.md IN ORDER, ONE AT A
TIME. After each one: run the full suite, commit in plain natural language,
push the branch, open a pull request using the template in section 4 of
BACKEND_HARNESS.md, and STOP. Do not begin the next prompt until I tell you
the previous one is merged.

HARD RULES, in order of importance:

1. ADD, NEVER ALTER. Every task is additive. If a task appears to require
   changing the behaviour of an existing module, STOP and tell me. The
   acceptance test for every task includes "the existing tests still pass".

2. A NEW PAYLOAD PARAMETER MUST DEFAULT TO TODAY'S BEHAVIOUR. Changing a
   default alters inputs_digest for every stored run and breaks reproducibility
   against the 74 bundled analyses. If a task seems to need a different
   default, it is a new module, not a change to an old one.

3. STAY IN YOUR LANE. Backend tasks never touch web/. Field tasks never touch
   web/ either - the field interface lives in its own directory. Nobody edits
   shared/envelope.py, server.py routing or mcp_server.py without asking me
   first.

4. DO NOT CHANGE HOW THE PROJECT IS TESTED. Run `python -m pytest -q tests/`
   exactly as it runs today. No CI workflow, no pytest.ini, no conftest.py, no
   coverage tooling, no markers, no reorganisation of tests/. Add new test
   files beside the existing ones. If a test you did not write starts failing,
   that is a signal about your change - report it, never skip or delete it.

5. THE CONTRACT IS ENFORCED IN CODE. A result with no citations is refused. A
   gate may only claim "met" with a non-empty evidence string. An unmeasured
   value is the string "unknown", never 0. Wall-clock timings carry
   "volatile": True. The same seed and inputs must give the same result - use
   numpy.random.default_rng(seed), never datetime.now() in a calculation.

6. NEVER INVENT DATA. No fabricated accession number, no made-up citation, no
   invented threshold attributed to a paper. If you cannot find or fetch
   something, STOP and tell me. A missing item is a gap; a fabricated one ends
   the project.

7. Do not name any AI vendor or assistant anywhere in the repository; a
   pre-commit hook rejects the commit.

Before you start ANYTHING:
  git fetch origin
  git log --oneline origin/main -8      # has someone already done this?
  git branch -a                         # is there already a branch for it?
  git checkout main && git pull --ff-only origin main
  python -m pytest -q tests/            # must pass BEFORE you touch anything

If the suite is already failing before you start, say so and stop.

Begin with PROMPT 1. Tell me when it is pushed.
```

---

## The order, and why

Prompts 1–4 are **one body of work**: the judge asked three questions and
answering one without the others looks partial. Do them first and in order.

| # | Task | Answers | Branch | Est. |
|---|---|---|---|---|
| 1 | Decision thresholds | *"good or bad choice?"* | `feat/decision-thresholds` | 2 h |
| 2 | Sensitivity analysis | *"what if I change this?"* | `feat/sensitivity` | 3 h |
| 3 | Variant evidence tiering | *"what if we change this gene?"* | `feat/variant-tiers` | 2 h |
| 4 | Provenance trail | *"where is this from?"* | `feat/provenance-trail` | 1 h |
| 5 | Field view + entry split | second jury ask | `field/entry` | 3 h |
| 6 | Offline PWA | field view is useless online-only | `field/pwa` | 2 h |
| 7 | Marathi / Hindi / English | the real barrier | `field/i18n` | 2 h |
| 8 | Maps | spatial context | `field/maps` | 1.5 h |
| 9 | msprime cross-check | sheet names it | `feat/msprime` | 1.5 h |
| 10 | Doench, honestly | sheet names it | `feat/doench` | 1.5 h |
| 11 | Reference cross-checks | sheet names them | `feat/crosscheck` | 2 h |
| 12 | EVAL_REPORT | required output | `docs/eval-update` | 1 h |

---

## PROMPT 1 — Decision thresholds *(branch `feat/decision-thresholds`)*

```text
TASK 1. Every result must say whether its numbers are ACCEPTABLE, MARGINAL or
FAILING against a published threshold, and name who published it.

Background: a judge asked "how do I know this is a good choice or a bad one?"
and we had no answer. We report numbers and never say what counts as
acceptable. That is the difference between a calculator and decision support.
Conservation genetics has published thresholds - use theirs, never invent one.

1. Create shared/decision.py holding the thresholds as DATA, each with its
   source:

     THRESHOLDS = {
       "ne_short_term":  {"value": 50,   "op": ">=",
                          "label": "Effective population size, short term",
                          "source": "Franklin 1980, the 50/500 rule",
                          "why": "Below Ne 50, inbreeding depression becomes "
                                 "measurable within a few generations."},
       "ne_long_term":   {"value": 500,  "op": ">=",
                          "source": "Franklin 1980; Frankham 2014 argues 1000",
                          "why": "Below Ne 500 a population loses adaptive "
                                 "variation to drift faster than mutation "
                                 "replaces it."},
       "inbreeding_f":   {"value": 0.125, "op": "<",
                          "source": "standard studbook practice",
                          "why": "0.125 is the inbreeding of a first-cousin "
                                 "mating - the usual ceiling for a managed "
                                 "population."},
       "he_retention":   {"value": 0.90, "op": ">=",
                          "source": "CBSG / IUCN captive-breeding goal",
                          "why": "Retaining 90% of current heterozygosity over "
                                 "100 years is the standard programme target."},
     }

   Add a verdict(key, measured) returning
   {"key", "verdict": "ACCEPTABLE"|"MARGINAL"|"FAILS"|"unknown", "measured",
    "threshold", "op", "source", "why", "margin"}.
   MARGINAL is within 10% of the threshold on the failing side. A measured
   value of "unknown" MUST return verdict "unknown" and never a pass.

2. Wire it into features/population: report a verdict for realised Ne against
   both the short- and long-term thresholds, for inbreeding F, and for He
   retention. Add them under a new "verdicts" key in the returned dict, and add
   one citation per threshold naming its source.

3. Also wire features/crispr: a guide is only usable if it has no off-target
   within the declared mismatch floor. Report that as a verdict too.

4. Add tests/test_decision.py asserting: every threshold carries a source and a
   reason; "unknown" never returns a pass; MARGINAL triggers inside 10% and
   not outside; the verdict for a known population run matches what the metric
   already reports; and every verdict's cited source is a non-empty string.

5. Ask me before editing shared/envelope.py. If "verdicts" does not reach the
   client, tell me rather than changing the envelope yourself.

Do not change any existing metric, gate or limitation. Confirm the suite still
passes at 320 or better.
```

---

## PROMPT 2 — Sensitivity analysis *(branch `feat/sensitivity`)*

```text
TASK 2. Show how far each result moves when an input changes.

Background: a judge asked "what happens if I change this?" and we had no
answer at all. A single run is a point estimate. Sensitivity analysis varies
one input at a time, holds the rest fixed, and records how far the output
moves. It tells a conservation officer which assumptions the conclusion
actually rests on - if carrying capacity moves extinction risk ten times more
than mutation rate does, then habitat is the lever worth funding and genetics
is not.

1. Create shared/sensitivity.py with:

     def sweep(run_fn, base_payload, params, seed, outputs):
         """One-at-a-time sweep. For each parameter, re-run at its low and
         high value with everything else held at base, and record how far each
         named output moved."""

   `params` is {name: (low, high)}. Return, per parameter and per output:
   the base value, the low and high results, the absolute and relative swing,
   and the RANK of that parameter by swing. Rank is the point of the whole
   exercise.

2. Add a `sensitivity` payload flag, DEFAULT FALSE, to features/population,
   features/habitat and features/crispr. When false, behaviour is byte-for-byte
   what it is today - this is important, because the sweep is slow and must
   never run by accident.

   Sweep these, around their current defaults:
     population: carrying_capacity, founders, inbreeding_depression,
                 growth_rate, replicates
     habitat:    delta_temp, precip_change_pct, suitability threshold
     crispr:     mismatch budget, specificity floor

3. Report as a table ranked by swing, biggest first, plus a chart of kind
   "bar" so it renders as a tornado chart in the existing chart code. Do not
   write any new chart code and do not touch web/.

4. Keep it affordable. A sweep of five parameters is eleven runs. Cap the
   replicate count inside a sweep and SAY in the result that you did, with the
   number - a quietly reduced replicate count would make the swing look
   steadier than it is.

5. Add tests/test_sensitivity.py asserting: the flag defaults to off and the
   result is unchanged when off; a parameter with a genuinely larger effect
   ranks above one with a smaller effect; the sweep is deterministic under a
   fixed seed; and a parameter that moves nothing is reported with a swing of
   0 rather than omitted - silence and no effect are different claims.

Confirm the suite still passes at 320 or better.
```

---

## PROMPT 3 — Variant evidence tiering *(branch `feat/variant-tiers`)*

```text
TASK 3. For each genetic difference we find, say how strong the evidence is
that it matters - and never claim more than that.

Background, and you must hold this line: SEQUENCE ALONE CANNOT PREDICT AN
ORGANISM'S TRAITS. A tool that claims a given mutation causes a given outcome
is overselling, and a judge who knows biology will catch it. Clinical genetics
solved the same problem by grading EVIDENCE instead of asserting causation -
the ACMG/AMP framework assigns a tier from named, checkable codes. Adopt that
shape.

1. Create features/genomics/tiering.py assigning each variant a tier from
   evidence codes we ALREADY compute:

     PROT   changes the protein (nonsynonymous)        - from the codon walk
     CHEM   changes amino-acid chemistry class         - from the priority rank
     CONS   at a position evolution refuses to change  - from the constraint
                                                         scorer added in PR #23
     STOP   introduces or removes a stop codon
     FRAME  indel not a multiple of three (frameshift)
     SILENT synonymous - evidence AGAINST impact
     LIT    a publication mentions this gene           - Europe PMC, already
                                                         integrated

   Tiers: STRONG (PROT and CONS and (CHEM or STOP or FRAME)),
          MODERATE (PROT and (CONS or CHEM)),
          UNCERTAIN (PROT alone),
          LIKELY_NEUTRAL (SILENT, no other code).

2. MOST VARIANTS WILL BE UNCERTAIN. That is the correct answer, not a failure,
   and the result must say so in plain words. Add a line to limitations: these
   are evidence tiers, not predictions of an animal's traits, and laboratory
   work is the only thing that settles whether a variant matters.

3. Report the tier and its codes per variant in the existing ranked-loci table,
   as new columns. Do not remove a column.

4. Add tests/test_tiering.py asserting: a synonymous change never tiers above
   LIKELY_NEUTRAL; a variant with PROT+CONS+STOP tiers STRONG; every tier
   returned carries at least one code; the codes are derived from values the
   run already reports and not recomputed differently; and the limitations
   mention that these are not predictions.

Confirm the suite still passes at 320 or better.
```

---

## PROMPT 4 — Provenance trail *(branch `feat/provenance-trail`)*

```text
TASK 4. Make the chain behind a single number visible in one place.

Background: a judge asked "where is this coming from?". Everything needed is
already in the envelope - citations, accessions, the inputs digest, the
eligibility report - but nothing assembles it into a chain, so a reader sees
"98.386%" and a citation ID and has to reconstruct the rest.

This task adds NO new science. It is pure surfacing.

1. Add shared/provenance.py with trail(result, metric_id) returning the full
   chain for one figure: the input files and their accessions, the method and
   its parameters, the eligibility criteria that applied and what each removed,
   the citations, and the inputs_digest that reproduces it.

2. Expose it on the server as GET /api/provenance/<run_id>/<metric_id>. Adding
   a route is allowed; changing an existing one is not.

3. Add it to the MCP server as a tool, explain_figure, so an assistant quoting
   a number can also fetch where it came from. mcp_server.py has a test
   asserting every registered module has a tool - keep it green.

4. Add tests/test_provenance.py asserting: the trail for a real genomics metric
   names both accessions; it lists the eligibility criteria that applied; an
   unknown metric id is refused with a readable error rather than an empty
   trail; and the digest in the trail matches the run's own.

Do not touch web/. If the trail should appear on screen, say so in the pull
request and somebody in the UI lane will surface it.

Confirm the suite still passes at 320 or better.
```

---

## PROMPT 5 — Field view and entry split *(branch `field/entry`)*

```text
TASK 5. Build a second interface, for the person who walks the forest.

Background - read docs/ROUND2_PLAN.md section 2 first. The user is a forest
beat guard. They patrol 10-20 km a day on foot or motorbike, have no
connectivity inside a reserve, work in Marathi or Hindi rather than English,
and use a low-end shared Android phone in bright sun. India's official
M-STrIPES system is already an offline Android app for exactly this job, so the
pattern is proven.

THE KEY INSIGHT: the guard is NOT a consumer of genomics. They are the SOURCE
of the occurrence data the habitat model runs on - GBIF records come from
people like them. This is a different product, not a translation of the
dashboard.

1. Create a NEW directory `field/` - do not touch web/, somebody else is
   working there. Serve it from the existing static handler; adding a prefix is
   allowed.

2. A landing screen in the existing visual language with TWO routes:
     - Command centre -> the existing dashboard, unchanged
     - Field          -> the new view
   NO AUTHENTICATION. Put on the screen, in words: "This is a role switch, not
   a login. Nothing here is protected." A password box that authenticates
   nothing is worse than none, and we will not claim security we do not have.

3. The field view holds four things and nothing else:
     a. Report what I found - carcass, snare, pugmark, conflict, felling, fire.
        One-tap category, photo, GPS, timestamp.
     b. Where am I and what is here - the habitat layer for this location: is
        it a corridor, a weak link, a high-suitability patch?
     c. What to watch on this beat - the weak links and corridors the science
        modules already identify, as a short list of PLACES, not a model.
     d. Was my report received - a visible sync queue. Trust depends on it.

4. Design consequences, not preferences: touch targets at least 48px, high
   contrast for direct sunlight, no hover-only affordance, no dense table, works
   one-handed, large type.

5. Add tests/test_field.py asserting the routes serve, the entry screen offers
   both destinations, and the field view renders with no console error. Use the
   Playwright pattern already in the repository.

Confirm the suite still passes at 320 or better.
```

---

## PROMPT 6 — Offline PWA *(branch `field/pwa`)*

```text
TASK 6. Make the field view work with the radio off.

Background: there is no connectivity inside a reserve. Offline is the PRIMARY
mode, not a fallback. A field tool that needs a network is not a field tool.

1. Add field/manifest.webmanifest and a service worker. Installable to the home
   screen, with icons, standalone display, and a name in all three languages
   once task 7 lands.

2. Cache the app shell on install. Every screen in the field view must open
   with the network off.

3. A report captured offline goes into IndexedDB and syncs when connectivity
   returns. The sync queue must be VISIBLE and must survive the app being
   closed - a guard who cannot see whether their report was sent will stop
   trusting it, and then stop filing them.

4. Never cache a scientific result. A stale habitat figure presented as current
   is worse than no figure. Cache the shell and the user's own captured
   reports, nothing else.

5. Add tests asserting: the manifest is valid and served; the service worker
   registers; the shell loads with the network blocked (Playwright supports
   offline emulation); a report captured offline survives a reload and appears
   in the queue.

Do not touch web/. Confirm the suite still passes at 320 or better.
```

---

## PROMPT 7 — Marathi, Hindi, English *(branch `field/i18n`)*

```text
TASK 7. Make the field view usable by someone who does not read English.

Background: in the Central India tiger landscape the working languages are
Marathi and Hindi. English is the language of the forms, not of the people
filling them in. This is the single biggest accessibility barrier in the whole
project.

1. Add field/i18n/ with mr.json, hi.json, en.json. Keys only - never a
   translated string hardcoded in a template.

2. A language switch in ONE TAP, visible on every screen, remembered across
   sessions. Default to Marathi if the device locale is mr, Hindi if hi,
   otherwise English.

3. An icon beside every label, never instead of one. An icon alone is
   ambiguous; an icon plus a word in the reader's language is not.

4. Devanagari needs more vertical space than Latin. Check that no label clips
   in Marathi, which is usually the longest of the three. Set lang on the html
   element so the right font is chosen.

5. IMPORTANT: do not machine-translate the species names and the incident
   categories and leave it there. Those are the words the job is done in and a
   wrong one makes a report useless. Mark anything you are not sure of in the
   pull request so a Marathi speaker on the team can check it before it ships.

6. Add tests asserting: all three files carry the same key set, with none
   missing; no key is left untranslated as its English fallback; the switch
   persists across a reload; every interactive element has an accessible name
   in the active language.

Confirm the suite still passes at 320 or better.
```

---

## PROMPT 8 — Maps *(branch `field/maps`)*

```text
TASK 8. Put the spatial layers on a real map.

Read this before choosing a provider. Google Maps needs a key, a billing
account and a live network call, which breaks the offline guarantee the field
view depends on. The problem statement itself names Deck.gl and MapLibre.
MapLibre with OpenStreetMap tiles is free, open, and CACHES TILES OFFLINE.

Use MapLibre for the field view. If Atharv still wants Google Maps in the
command centre, that is a separate task and both can coexist - ask before
adding it.

1. Render the Central India habitat grid, the corridors and the weak links on a
   real basemap, using the real coordinates already in
   real_data/habitat/central_india_tiger_baseline_grid.json.

2. Cache tiles for the beat area so the map works offline.

3. Show the guard's own GPS position against the layers - that is the question
   they actually have: "what is here, where I am standing".

4. Unsurveyed cells must be drawn as UNKNOWN - hatched, not coloured as
   unsuitable. The whole project's claim is that unknown is never zero, and a
   map that paints an unsurveyed cell the same as a dead one breaks it in the
   most visible possible way.

5. Add tests asserting the map renders, the layers draw from real coordinates
   rather than placeholders, and unsurveyed cells are visually distinct.

Confirm the suite still passes at 320 or better.
```

---

## PROMPTS 9–11 — the named tools

These are tasks D, E and F from `docs/BACKEND_HARNESS.md` section 3. **Use
those prompts as written** - they are already scoped and tested.

| Prompt | Task | Branch |
|---|---|---|
| 9 | msprime cross-validation of the Wright-Fisher model | `feat/msprime` |
| 10 | Doench scoring, implemented properly or honestly named | `feat/doench` |
| 11 | Biopython / MAFFT and Cas-OFFinder cross-checks | `feat/crosscheck` |

The line that matters in all three: **a disagreement you found and explained is
worth more than an agreement you assumed.** Never tune our model to match the
reference and then report agreement.

---

## PROMPT 12 — EVAL_REPORT *(branch `docs/eval-update`)*

```text
TASK 12. Bring EVAL_REPORT.md up to date with everything that landed.

It is a REQUIRED OUTPUT on the problem statement, not a nice-to-have. A judge
reading only this file must be able to see every claim we make and the
measurement behind it.

Add, with real numbers from real runs, not from memory:
  - the decision thresholds and which verdicts the reference runs return
  - the sensitivity results: which input moves which output most, ranked
  - the variant tier distribution, and how many landed UNCERTAIN
  - the extinct-species pair and its purifying-selection check
  - the eligibility counts for each module
  - whatever tasks 9 to 11 measured, disagreements included

KEEP AND EXTEND SECTION 6, "Honest gaps". Do not quietly delete a gap because
somebody closed it halfway. Specifically, these must stay until they are
genuinely fixed:
  - the population founders are synthetic; real studbook data needs an
    institutional relationship
  - the trophic amplification ratio is 0.9575, BELOW 1, and must not be
    described as amplification
  - rare IUPAC ambiguity codes are refused while N is accepted
  - the on-target score restates a published form and is not calibrated to
    laboratory cutting

That section is the reason the rest of the report is believed.
```

---

## After every prompt

```bash
python -m pytest -q tests/              # 320 or better, never fewer
python run_eval.py --stage pipeline     # the coupled chain still runs
python scripts/stage_rehearsal.py --hostile
python server.py                        # the dashboard still loads
```

The stage rehearsal is the one that matters most: the sheet's live test is
**pass/fail**, and a readable refusal is a pass while a traceback on the
projector is a fail.
