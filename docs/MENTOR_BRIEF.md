# DREAMON - Mentor Brief

**Read this before the mentoring round. It is written in plain English for a non-biologist.**

Audience: Atharv (to present), mentors, judges, and teammates. No biology background assumed.
Last updated: 18 December 2026, 13:05 IST.

---

## 1. What is DREAMON in one sentence

**DREAMON is a virtual laboratory for saving endangered species - it takes real DNA and real
map data, and tells a conservation team which small population is about to die out, what is
genetically wrong with it, and which rescue plan actually works.**

It is a **workbench**, not a chatbot. Every number on screen is *computed* by the software on
your own laptop. Nothing is guessed, and nothing is fetched from the internet while it runs.

---

## 2. Why this matters (the problem in plain words)

When a species drops to a few dozen individuals, two clocks start ticking at once:

1. **The genetic clock.** A tiny population is forced to breed with close relatives. Harmful
   traits that were rare start doubling up. Cubs get weaker each generation. Biologists call
   this *inbreeding depression*; in plain words, **the family tree folds in on itself**.
2. **The habitat clock.** The forest they live in is getting hotter and drier, and is being
   cut into disconnected islands by roads and farms. Even a genetically healthy animal cannot
   survive if there is nowhere left to live.

**The hard part is that these two clocks interact, and almost no tool looks at both.**
Geneticists model the DNA. Ecologists model the map. The animal experiences both at once.

A conservation officer therefore has to make a decision - *move which animals, to which forest,
in what order, before which year* - using evidence that does not join up. Getting it wrong
wastes years and money a species does not have.

**DREAMON joins the two clocks into one chain of evidence.** It reads the DNA, finds what is
broken, checks whether a proposed repair is safe, works out where the animals could still
physically live under a warmer climate, and then simulates which rescue plan leaves the most
survivors in 50 to 100 years. One click runs the whole chain.

---

## 3. Why the name "DREAMON"

Two honest framings - pick whichever you are comfortable defending:

- **The plain story.** Bringing a species back from the edge sounds like a dream. The software
  exists so it is not *only* a dream - so the plan can be checked, measured and argued about
  before anyone touches a real animal. *Dream on* - but bring the arithmetic.
- **As an acronym:** **D**NA **R**escue, **E**cology **A**nd **M**odelling **O**f
  **N**ear-extinct species.

> **Say the plain story first.** The acronym is a label we fitted to the software afterwards,
> not the reason the name was chosen. Mentors respect "here is what it means" more than a
> backronym presented as history.

---

## 4. What a person actually sees and does

You open one page. On the left is a list of eight tools. You pick one, you fill in a short
form (or accept the defaults), you press **Run**, and you get an answer with its workings
attached.

Every result has the same three layers, so a non-expert and an expert can both use it:

| Layer | What it shows | Who it is for |
|---|---|---|
| **The plain answer** | One or two sentences of ordinary English: what was found and what it means | Anyone |
| **The figures** | Charts and a table of measurements, each with an ID like `GN-M1` | A reviewer |
| **The evidence** | For every single number: which formula produced it, which input it came from, and what the software is *not* claiming | A scientist or judge auditing you |

That third layer is the part most hackathon projects do not have, and it is the part that wins
arguments. **You can click any number and see where it came from.**

---

## 5. The eight tools, in plain English

| # | Tool | The question it answers | Status |
|---|---|---|---|
| 1 | **Coupled workbench** | "Run the whole chain and tell me if this rescue plan works." | Built |
| 2 | **Comparative genomics** | "What is genetically different between the endangered animal and its healthy relative?" | Built |
| 3 | **CRISPR safety** | "If someone proposed a genetic repair, where else in the genome might it cut by mistake?" | Built |
| 4 | **Genetic-rescue optimizer** | "Which breeding and translocation plan leaves the most animals alive in 100 years?" | Built |
| 5 | **Habitat map** | "Where could this species still live today, and where could it live after +2.5 C of warming?" | Built |
| 6 | **Find weak links** | "Which single forest patch, if lost, splits the whole network in two?" | Built (teammate) |
| 7 | **Reconnect habitats** | "What is the cheapest strip of land to restore so two cut-off forests join up again?" | Built (teammate) |
| 8 | **Inspector & Copilot** | "Explain this result to me, and show me the published papers behind it." | Built (teammate) |

### What each one is really doing, without jargon

**2. Comparative genomics.** DNA is a four-letter text, millions of letters long. The tool lines
up the endangered animal's version of a gene against a healthy relative's version and finds
every place they differ. Then - and this is the useful part - it sorts those differences into
*differences that matter* and *differences that do not*. Most changes to DNA are silent: the
cell builds the same protein anyway. A few change the protein, and a very few break it. The
tool ranks them so you look at the handful that matter instead of the thousands that do not.

**3. CRISPR safety.** CRISPR is molecular scissors that can be aimed at a 20-letter address in
the genome. The danger is that the same 20 letters, or something close enough, appear somewhere
else too - so the scissors cut in the wrong place. This tool reads the whole genome and reports
every near-match, then scores how risky each proposed guide is. **It is an audit tool: it tells
you what could go wrong, it does not tell anyone to perform an edit.**

**4. Genetic-rescue optimizer.** This is a simulation of 50 to 100 generations of breeding. It
starts with 12 founder animals and runs four plans side by side - do nothing, bring in unrelated
animals, choose the breeding pairs carefully, and so on - then reports how many populations went
extinct under each plan. Because the simulation is seeded, **the same inputs always give exactly
the same answer**, which is what makes it an argument rather than an anecdote.

**5. Habitat map.** A grid laid over a real landscape. Each cell gets a suitability score from
its temperature, rainfall and elevation. Then the whole grid is re-scored under a hotter, drier
climate, and you see which cells drop out. The number of animals the land can support falls with
it.

**6 & 7. Weak links and corridors.** Treats the forest network as a graph. "Weak links" finds the
patches that are holding the network together - lose one and the network snaps in half. "Reconnect
habitats" finds the cheapest route to restore between two separated patches.

---

## 6. The data is real - this is the strongest card you hold

**Most hackathon projects at this level are running on invented numbers. This one is not.**

### Real DNA (from Ensembl, the public genome database)

The gene is **TRPV3**, which is involved in how a mammal senses heat - directly relevant to a
species facing a warming climate. We pulled the real, published sequence for three cats:

| Animal | Status | What we have |
|---|---|---|
| **Amur tiger** (*Panthera tigris altaica*) | Endangered - the species we care about | 2,355 letters of coding DNA |
| **African lion** (*Panthera leo*) | Vulnerable - a close relative | 2,376 letters |
| **Domestic cat** (*Felis catus*) | Safe - the healthy reference | 2,376 letters, plus a 34,454-letter full gene region |

Each sequence carries its official Ensembl ID and genome coordinates, so a mentor can look it up.

> **The proof it is real:** DNA codes for protein. We translated our assembled DNA into protein
> and compared it against the protein Ensembl publishes separately. **All three matched 100%,
> with zero mismatches.** If we had fabricated or mis-assembled a single letter, that check
> would have failed. This is the single best answer to "is your data real?"

### Real landscape (GBIF + Copernicus + ERA5)

A **192-cell grid over the Central India tiger landscape** - Satpura, Melghat, Pench, Kanha and
Tadoba, the forests around Nagpur. Each cell carries:

- **Where tigers have actually been seen** - 2,117 real *Panthera tigris* occurrence records from
  GBIF, the global biodiversity database
- **Real elevation** - Copernicus satellite elevation data, 180 m to 1,098 m across the grid
- **Real 2023 weather** - ERA5 climate archive, every day of 2023. Annual mean temperature across
  the grid runs 21.24 C to 27.55 C, rainfall 791 mm to 2,045 mm

**This is your own region.** You are not demonstrating on a toy map - you are demonstrating on
the tiger forests next to your college.

### What is still synthetic, and why that is also correct

A second, clearly separated folder holds **synthetic sequences with deliberately planted
errors**. These are not a shortcut - they are the test rig. We hid 12 protein-changing
mutations and 11 off-target CRISPR sites in them, then checked whether the software finds
exactly those and nothing else.

- **12 out of 12** planted protein-changing mutations recovered
- **11 out of 11** planted off-target sites found, at the exact coordinates

**You cannot measure accuracy on real data, because on real data nobody knows the right
answer.** The synthetic set is how we prove the engine is correct; the real set is how we prove
it works on the real world. Say it exactly that way - it turns an apparent weakness into
methodology.

---

## 7. Results already measured on the real data

Run with `python real_data/run_real_tests.py` - total time **9.63 seconds**.

**Genomics - and note the sanity check, which is the interesting bit:**

| Comparison | DNA identity | Differences found |
|---|---:|---:|
| Tiger vs **lion** (close relative) | **98.386%** | 38 |
| Tiger vs **domestic cat** (distant relative) | **97.834%** | 51 |

The tiger came out **more similar to the lion than to the house cat** - which is biologically
correct and which nobody told the software. **Nothing in the code knows what a lion is.** It
recovered the family tree from the letters alone. If a mentor asks whether your tool actually
works on real biology, this is the answer.

**CRISPR safety, on the real 34,454-letter cat gene region:**

- 5,595 possible cut sites located
- 8 candidate guides evaluated, best scoring 0.978 on-target
- A 4-guide non-clashing set selected
- Whole-genome-region near-match scan: **5.9 milliseconds**

**Speed (why the engineering matters):** the standard way to compare two DNA sequences gets
slow and memory-hungry fast. We use a restricted-band method instead. At 2,400 letters it is
**10.3x faster and uses 23.5x less memory**, and we verified it produces the **identical**
answer. The off-target search uses an index that is **65x faster** than checking every position,
and again returns the identical set of hits. **Both speedups are proven equal, not approximated.**

**Tests:** 112 passing tests.

---

## 8. How it is built (the technical answer, kept short)

| Layer | Choice | Why, in one line |
|---|---|---|
| **Backend** | Python 3.14 standard library HTTP server | No framework to install, no version to break on demo day |
| **Science** | numpy / scipy / scikit-learn | The numerical work is vectorised, not looped |
| **Frontend** | Plain JavaScript modules, no build step | Nothing to compile; the file you edit is the file that runs |
| **Charts** | Hand-written SVG | No charting library; works offline, light and dark mode |
| **Network** | **Zero calls during a science run** | Cannot fail on hackathon wifi, cannot leak data |
| **Reproducibility** | Every run seeded and fingerprinted (SHA-256) | Same inputs always give the same answer, provably |

**The design rule that matters most:** *the computer never reports a guess as a measurement.*
If a value is unknown, it prints "unknown" - never `0`. If a result has no supporting evidence,
the server refuses to return it at all. This is enforced in code, not by convention.

---

## 9. What is being added right now (after this brief was written)

Current time: **13:05**. Mentoring round: **after 14:00**.

| # | What | Why | Est. |
|---|---|---|---|
| 1 | **Plain-English layer on every tool** - a "What this means" panel above every result, written for a non-biologist | You said the dashboard reads too biological. This fixes it at the source. | 20 min |
| 2 | **Gemini narration** - your API key wired in server-side so the lab can explain any result in conversational English, with the offline fallback kept | So you can demo "explain this to me" live | 15 min |
| 3 | **Lab visuals** - a DNA double helix, sequence-difference ribbon and PAM-site track drawn as SVG, so it reads as an instrument rather than a form | You asked it to feel like a real bio lab | 20 min |
| 4 | **Real data wired into the UI** - the tiger/lion/cat sequences and the Central India grid selectable as one-click presets | So the demo runs on real data without typing | 10 min |
| 5 | **README rewritten** in this same plain register, with the real-data provenance up front | It is the first thing a judge opens | 10 min |
| 6 | **Deploy + link in the repo** | So mentors can open it without your laptop | 15 min |

**Expected ready: 14:00.** Items 1, 2 and 4 are the ones that change the demo; if time runs
short, 3 and 6 are the ones to drop, and the local server still demonstrates everything.

### Deployment - done, with one honest caveat

**Live at [dreamon-green.vercel.app](https://dreamon-green.vercel.app).**

It runs the **real server**, not a mock: the same request handler and the same engines as the
laptop. Measured on the deployed copy:

| Lab | Hosted run time |
|---|---:|
| Habitat map | 1.6 s |
| Comparative genomics, real tiger vs lion | 2.4 s |
| CRISPR safety, real 34,454 bp cat locus | 3.2 s |
| Genetic-rescue optimizer, 20 replicates | 11-15 s |
| Coupled pipeline, 4 stages | ~3.5 s compute |

**The caveat, and say it plainly if asked:** a serverless function is cut off after a fixed
number of seconds, and a cold start is charged against that budget. So **the first heavy run
after the site has been sitting idle can time out** - the genetic-rescue optimizer failed once
at exactly 10 seconds from cold, then completed in 11 and 15 seconds once warm. **Press Run
again and it completes.** Saved runs also live in `/tmp` on the host, so they do not persist
between instances.

**For the mentoring round, demo from the laptop** (`python server.py`) - no timeout, runs
persist, and the Gemini narration key is configured there. Use the link for anyone who wants to
click around afterwards without cloning the repository.

---

## 10. Questions a mentor will ask, and the answers

**"Is this real data or did you make it up?"**
Real, and provable. The DNA has Ensembl accession IDs you can look up, and we verified our
assembly by translating it to protein and matching it against Ensembl's separately published
protein - 100%, zero mismatches. The landscape is real GBIF tiger sightings on real Copernicus
elevation and real ERA5 2023 weather. There is also a synthetic test set, clearly labelled,
which exists to measure accuracy - because on real data nobody knows the true answer.

**"Is this just a wrapper around an AI model?"**
No. The AI layer only rewrites numbers that have already been computed into plain English, and
it is physically prevented from inventing a number. Turn the internet off and every scientific
result is identical - the AI layer falls back to pre-written explanations. The science is
arithmetic, not a language model.

**"Are you telling people to edit tiger genomes?"**
No. The CRISPR module is an **audit** tool - it reports where a proposed guide could cut by
mistake. It is the safety check, not the instruction. The scoring is a reimplementation of
published methods with every weight visible on screen; it ranks guides, it does not predict
real-world cutting efficiency, and we say so in the interface.

**"What is actually novel here?"**
The coupling. Genetics tools and habitat tools both exist; they do not talk to each other. Here
the genomics result feeds the CRISPR audit, which feeds the population simulation, which is
constrained by the habitat model under climate warming - and every hand-off is recorded and
auditable. One click, four stages, one chain of evidence.

**"What does it not do?"**
It is a prototype for exploring scenarios, not a validated predictor. The CRISPR scores are not
calibrated against laboratory cutting results. The population model uses standard published
equations but is not fitted to a specific real tiger population. It should inform a conversation
between conservation scientists, not replace one. **Saying this out loud makes everything else
you said more credible, not less.**

---

## 11. For teammates

Your modules are merged and live in the dashboard: **weak links** (articulation-point detection),
**corridors** (least-cost path) and **inspector & copilot**. Each has its own explainer in
`docs/`. You can each demo your own tool from the same page and explain your own algorithm -
the architecture deliberately keeps the modules independent so that works.

---

## 12. Using this with GPT to build the pitch

This file is written so you can paste it whole into GPT and ask for a pitch. Useful prompts:

- "Turn section 2 into a 60-second opening that a non-scientist panel will follow."
- "From sections 6 and 7, write the three sentences that prove our data is real."
- "From section 10, rehearse me - ask the hardest question and critique my answer."

**Lead with the problem (section 2), prove the data (section 6), show the coupling (section 10,
'what is novel'), and close with the limits (section 10, 'what it does not do').** The limits
are not a weakness in a pitch about endangered species - they are the reason a scientist would
trust you with one.
