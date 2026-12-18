# Round 2 — what the judges asked for, what it means, and when each lands

**Written 19 December 2026.** Everything here comes from jury feedback. Sections
1–3 are research into what was actually being asked; section 4 is the build
order with times; section 5 is who does what.

---

## 1. The question we had no answer to

The judge asked, pointing at the DNA view:

> *"Where is this output coming from? What happens if I change this? How do I
> know this is a good choice or a bad one?"*

Those are three different questions and **we currently answer one and a half.**
Each has a real, standard answer in biology — we are not inventing a method,
we are adopting one.

### 1.1 "Where is this coming from?" — provenance ✅ mostly done

Every figure already carries citations, every run carries an `inputs_digest`,
and real sequences carry their accession and a protein-parity check.

**What is missing:** the chain is not *shown*. A reader sees `GN-M1: 98.386%`
and a citation ID. They cannot see, in one view: this number came from *these
two accessions*, aligned by *this method*, under *these criteria*, excluding
*this much*. Everything needed is in the envelope — nothing displays it as a
chain.

→ **Build: a provenance trail per figure.** No new science, pure surfacing.

### 1.2 "What happens if I change this?" — sensitivity analysis ❌ missing entirely

This is the real gap, and it is the one with a textbook answer.

**The method is called sensitivity analysis.** You vary one input at a time,
hold the rest fixed, and record how far the output moves. It tells you two
things a single run never can:

- **Which inputs actually matter.** If doubling the mutation rate moves
  extinction probability by 1% but dropping carrying capacity by 10% moves it
  by 30%, then habitat is the lever and genetics is not — and that changes what
  a conservation officer should spend money on.
- **How much to trust the answer.** A result that flips when an input moves 5%
  is a different kind of claim from one that holds across the plausible range.

**The honest framing for a judge:** *"A single number is a point estimate. We
report how far it moves across the plausible range of each input, so you can
see which assumptions the conclusion actually rests on."*

→ **Build: one-at-a-time sensitivity sweep on every module**, reported as a
tornado chart — inputs ranked by how much they move the answer.

### 1.3 "How do I know this is a good or bad choice?" — decision thresholds ❌ missing

We report numbers. We do not say what counts as **acceptable**, and we do not
cite anybody for it. That is the difference between a calculator and
decision support.

Conservation genetics has published thresholds. **We should use theirs, not
invent ours.**

| Decision | Published criterion | Source |
|---|---|---|
| Is the population viable short-term? | **Ne ≥ 50** — the level below which inbreeding depression bites within a few generations | the **50/500 rule**, Franklin 1980 |
| Is it viable long-term? | **Ne ≥ 500** — enough to keep adaptive variation against drift. Many now argue 1,000 | Franklin 1980; Frankham 2014 |
| Is inbreeding acceptable? | **F < 0.125** — the equivalent of first-cousin mating | standard studbook practice |
| Is genetic variety being held? | **retain ≥ 90% of current heterozygosity over 100 years** | the standard captive-breeding goal (CBSG/IUCN) |
| Is a CRISPR guide usable? | **no off-target at ≤ 3 mismatches in an exon**, specificity above a declared floor | standard guide-design practice |
| Is the habitat sufficient? | carrying capacity must exceed the Ne target, not merely be positive | follows from the above |

→ **Build: every result states a verdict against a cited threshold** —
`ACCEPTABLE` / `MARGINAL` / `FAILS`, naming the criterion and who published it.

### 1.4 The one about the DNA specifically

> *"If we change this gene, what happens?"*

**Here is the honest bioengineering answer, and it must be said plainly:
sequence alone cannot predict an organism's traits.** Anyone claiming otherwise
from a tool like this is overselling. What a tool *can* do is grade the
evidence that a change matters, and say how strong that evidence is.

Clinical genetics solved this problem already. The **ACMG/AMP framework** does
not say "this mutation causes disease" — it assigns an evidence tier
(*Pathogenic / Likely pathogenic / Uncertain significance / Likely benign /
Benign*) from a set of named evidence codes, each of which can be checked.

**We should adopt the same shape.** For each variant we find, report a tier and
the codes behind it:

| Code | Evidence | Where we already compute it |
|---|---|---|
| `PROT` | Changes the protein (nonsynonymous) | `GN-M5` |
| `CHEM` | Changes amino-acid chemistry class | the priority ranking |
| `CONS` | Falls at a position evolution has refused to change | the constraint scorer (PR #23) |
| `STOP` | Introduces or removes a stop codon | the priority ranking |
| `FRAME` | Indel not a multiple of three — frameshift | `GN-M3` |
| `SILENT` | Synonymous — evidence **against** functional impact | `GN-M6` |
| `LIT` | A publication mentions this gene | Europe PMC, already integrated |

A variant with `PROT + CHEM + CONS` is a strong candidate. One with `SILENT`
alone is not. **Most will land in "uncertain", and saying so is the correct
answer** — that is what the clinical framework does too.

→ **Build: variant tiering with explicit evidence codes**, and a plain-English
line per tier saying what it does and does not mean.

---

## 2. The field worker — who they actually are

The jury asked who, other than a conservation scientist, would use this. The
answer is the **forest guard / beat watcher**, and in India that is a specific,
well-documented job.

**Research findings that shape the design:**

- A beat guard patrols a defined beat on foot or motorbike, often **10–20 km a
  day**, and is the person who physically finds a carcass, a snare, a pugmark or
  a tree felled.
- They record sightings and incidents. India's **M-STrIPES** system (Monitoring
  System for Tigers: Intensive Protection and Ecological Status) is the official
  tool, and it is an Android app with offline capture — **so the pattern we are
  copying already exists and is proven in this exact context.**
- **Connectivity is absent or intermittent** inside a reserve. Anything that
  requires a live connection is useless.
- **Language is the real barrier.** In the Central India landscape the working
  languages are **Marathi and Hindi**; English is the language of the forms, not
  of the people filling them in.
- Devices are **low-end Android phones**, often shared, frequently low on
  battery, used in bright sun and in rain.

### What that means for the build — design consequences, not preferences

| Finding | Consequence |
|---|---|
| No connectivity | **PWA, offline-first.** Capture must work with the radio off and sync later. Not a nice-to-have — the primary mode. |
| Language barrier | **Marathi / Hindi / English**, switchable in one tap, remembered. Big type. Icons beside every label, never instead of one. |
| Walking, one-handed, in sun | Large touch targets, **high contrast**, no hover-only affordance, no dense table. |
| Low-end shared devices | No heavy framework, small payload, no account. |
| They report, they do not model | **Different information architecture, not a translation.** A scientist asks "what if"; a guard says "this is what I saw, here". |

### What the field view should actually contain

Not a simplified command centre. A different product:

1. **Report what I found** — carcass, snare, pugmark, conflict, felling, fire.
   Photo, GPS, timestamp, one-tap category. Works offline.
2. **Where am I, and what is here?** — the habitat layer for the guard's own
   location: is this a corridor, a weak link, a high-suitability patch?
3. **What should I watch on this beat?** — the weak links and corridors the
   science modules already identify, as a short list of places, not a model.
4. **Was my report received?** — a sync queue they can see. Trust depends on it.

**The honest framing:** the guard is not a consumer of genomics. They are the
**source of the occurrence data** the habitat model runs on — GBIF records come
from people like them. Closing that loop is the actual contribution: the
scientist's model is only as good as the guard's observations, and right now
there is no path from one to the other.

---

## 3. The entry split

**No authentication.** The jury asked for two doors, not a security system, and
a login that does not authenticate but looks as though it does would be worse
than none.

A landing screen in the current visual language, two routes:

- **Command centre** — the existing dashboard, unchanged.
- **Field** — the PWA view above.

State it plainly on the screen: *"This is a role switch, not a login. Nothing
here is protected."* A judge will respect that far more than a fake password
box, and we will not be caught claiming security we do not have.

---

## 4. Build order and timing

Ordered by what a judge asked for, weighted by what is at risk.

| # | Work | Why | Est. | Status |
|---|---|---|---|---|
| 1 | **Inclusion / exclusion criteria** | Jury asked directly | — | ✅ **done** (#22, #24) |
| 2 | **Decision thresholds + verdicts** | *"good or bad choice?"* | 2 h | next |
| 3 | **Sensitivity analysis** | *"what if I change this?"* | 3 h | next |
| 4 | **Variant evidence tiering** | *"what happens if we change this gene?"* | 2 h | next |
| 5 | **Provenance trail per figure** | *"where is this coming from?"* | 1 h | surfacing only |
| 6 | **Field view + entry split** | Jury asked directly | 3 h | new |
| 7 | **PWA, offline-first** | Field view is useless online-only | 2 h | new |
| 8 | **Marathi / Hindi / English** | The real barrier | 2 h | new |
| 9 | **Maps** | Spatial context for both views | 1.5 h | needs API key |
| 10 | **Remaining harness tasks** (D, E, F) | Named tools on the sheet | 3 h | Vedarth |
| 11 | **EVAL_REPORT update** | Required output | 1 h | continuous |

**Items 2–5 are one body of work** and should land together: they are the
judge's three questions, and answering one without the others looks partial.

### On maps

Google Maps needs a key, a billing account, and a network call — which breaks
the offline guarantee the field view depends on. **Recommendation: use
MapLibre with OpenStreetMap tiles**, which the sheet itself names
(`Deck.gl / MapLibre`), is free, open, and **caches tiles offline**. If a Google
key is wanted for the command centre as well, both can coexist. Say the word
and this changes.

---

## 5. Who does what

| Lane | Branch | Work |
|---|---|---|
| **Vedarth** | `feat/` | Harness tasks D, E, F — msprime, Doench, cross-checks |
| **Nikhil** | `ui/` | Command-centre styling and tests — unchanged |
| **Backend** | `feat/` | Items 2–5, the judge's three questions |
| **Field** | `field/` | Items 6–8, a new directory, no `web/` collision |
| **Atharv** | — | Merge authority, pitch, real-data sourcing |

**Nobody edits another lane's files.** The field view goes in its own directory
precisely so it cannot collide with the command centre work already in flight.

---

## 6. On replacing the synthetic data

The request was to remove synthetic data wherever possible. **Partly yes, and
partly no — and the "no" matters.**

**Replace where real data exists.** Cheetah and red wolf were not found on NCBI
under those names; the search should be retried against mitochondrial genomes
and whole-genome assemblies rather than single genes.

**Keep the planted-truth fixtures, and keep saying what they are.** They are not
a shortcut — they are the only way we can state an accuracy figure at all.
**12/12 variants and 11/11 off-targets recovered** is measurable *because* the
answer was planted. On real data nobody knows the true answer, so no accuracy
number can be computed from it.

> Real data proves the tool works on the world. Synthetic data proves it is
> correct. Say it in that order and it is a methodology strength; remove the
> synthetic set and we lose the only accuracy claim we have.

**The one thing still genuinely synthetic and not defensible as a test rig** is
the population founders. That needs real studbook or pedigree data, which is
held by breeding programmes and needs an institutional relationship. It should
be named as a gap, not hidden.
