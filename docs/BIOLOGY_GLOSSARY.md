# Every biology term on the SDG-02 sheet, explained

**Written for someone with no biology background.** Each entry: what it means in
plain words, why it matters for saving a species, and where DREAMON implements
it so you can point at it.

Read top to bottom and the whole problem statement becomes readable.

---

## Part 1 — The two words in the title

### Comparative genomics

**Plain words.** DNA is a four-letter text, millions of letters long. Comparative
genomics means putting two organisms' versions of the same stretch of that text
side by side and reading off every place they differ.

**Why it matters.** An endangered animal and its healthy relative are mostly
identical. The handful of places they differ is where the problem — or the
adaptation — lives. You cannot look for what is broken until you know what
"normal" looks like.

**In DREAMON.** `features/genomics/` — tiger against lion against domestic cat.

### Genetic rescue

**Plain words.** Deliberately breeding unrelated individuals into a tiny,
inbred population to restore its genetic variety.

**Why it matters.** It is one of the few interventions that demonstrably works.
The textbook case is the Florida panther: down to ~26 animals with heart
defects and kinked tails, eight Texas pumas were introduced in 1995, and the
population recovered. **This is the thing our population module is simulating.**

**In DREAMON.** `features/population/` — Arm B (introduce unrelated founders)
against Arm A (do nothing).

---

## Part 2 — Reading DNA

### Locus (plural: loci)

**Plain words.** A specific address in the genome — "the stretch of DNA at this
position on this chromosome". A gene sits at a locus.

**In DREAMON.** `real_data/crispr/felis_catus_TRPV3_locus.fasta` is 34,454
letters of DNA from one address in the cat genome: `chrE1:13553687-13588140`.

### Orthologous / ortholog

**Plain words.** The *same* gene in two different species, inherited from a
shared ancestor. A tiger's TRPV3 and a lion's TRPV3 are orthologs.

**Why it matters, and why the sheet insists on it.** You may only compare
orthologs. Comparing a tiger's TRPV3 against a lion's *different* gene would
produce differences that mean nothing — the sequences were never supposed to
match. **Getting this wrong invalidates everything downstream.**

**In DREAMON.** Every genomics preset is an ortholog pair, and the module
refuses a pair with no shared 12-letter word, because without one they are
probably not orthologs at all.

### FASTA

**Plain words.** The standard text format for DNA. A `>` header line, then the
letters.

```
>DQ648859.1 Mammuthus_primigenius MC1R CDS
ATGCCCATGCAGGGAGCCCAAGGGAGGCTGCGAGGCTCC...
```

**In DREAMON.** `shared/bio.py` → `parse_fasta()`.

### Coding sequence (CDS)

**Plain words.** The part of a gene that actually gets turned into protein, with
the non-coding spacers removed and the pieces joined up.

**Why it matters.** A change in the coding sequence can change the protein. A
change outside it usually cannot. Looking at the CDS is how you focus on changes
that could do something.

**In DREAMON.** Files ending `_cds.fasta` are coding sequence; files ending
`_locus.fasta` are the whole genomic region including the spacers.

### Living surrogate

**Plain words.** The closest living relative of an extinct or endangered
species, standing in for it.

**Why it matters.** You cannot study a mammoth — it has been gone 4,000 years.
But the Asian elephant is its closest living relative, so differences between
them tell you what was distinctive about the mammoth. In de-extinction work the
surrogate is also the animal whose cells would be edited.

**In DREAMON.** Asian elephant for woolly mammoth; domestic cat for the big cats.

---

## Part 3 — Which differences matter

### Codon

**Plain words.** DNA is read three letters at a time. Each triplet — a codon —
specifies one amino acid, the building blocks of protein.

**In DREAMON.** `shared/bio.py` → `CODON_TABLE`.

### Synonymous vs nonsynonymous — **the most important distinction on the sheet**

**Plain words.** The genetic code is redundant: several codons specify the same
amino acid. So a DNA change can be:

- **Synonymous** — the letter changed, the amino acid did not. The protein is
  identical. Usually harmless.
- **Nonsynonymous** — the letter changed and the amino acid changed with it. The
  protein is now different. *This one might matter.*

**Why it matters.** Most differences between two species are synonymous — random
accumulated noise. Only nonsynonymous changes can alter how an animal functions.
**A tool that reports all differences equally has told you nothing useful.**

**In DREAMON.** `features/genomics/` reports them separately: `GN-M5` fixed
nonsynonymous, `GN-M6` synonymous drift. The sheet's phrase *"isolating fixed
functional nonsynonymous edits while filtering neutral drift"* means exactly
this, and it is **30 of the 100 points.**

### Neutral drift

**Plain words.** Changes that accumulate purely by chance, carrying no advantage
or disadvantage. Background noise in the genome.

**Why it matters.** Drift is the baseline you must subtract. A difference is
only interesting if it stands out from how much drift you would expect anyway.

### Fixed

**Plain words.** A variant that every individual in the population carries —
it has gone from "some have it" to "all have it".

**Why it matters.** A fixed difference is a consistent species-level difference,
not one animal's quirk.

### Transition / transversion (Ti/Tv)

**Plain words.** DNA's four letters fall into two chemical families. A→G or C→T
swaps within a family (a **transition**); A→T or G→C swaps between families (a
**transversion**).

**Why it matters — this is a data-quality check.** Chemistry makes transitions
roughly twice as likely, so **real** sequence divergence shows a Ti/Tv ratio
near 2. A ratio near 0.5 is what you would get from random letters. **A ratio far
off 2 is a warning that your data or your alignment is wrong.**

**In DREAMON.** `GN-M4`.

### Alignment

**Plain words.** Lining two sequences up so that corresponding positions sit in
the same column, inserting gaps where one has letters the other lacks.

**Why it matters.** Everything else depends on getting this right. Line them up
wrong and every "difference" you report is an artefact.

**In DREAMON.** `shared/bio.py` → `banded_nw()` (Needleman–Wunsch, restricted to
a band around the diagonal for speed), checked against `naive_nw()`, the full
slow version, which returns the identical answer.

### Indel

**Plain words.** An insertion or a deletion — one sequence has letters the other
does not.

**Why it matters.** If an indel's length is not a multiple of three it shifts
the reading frame, and every codon after it is garbage. Indels are often far
more damaging than single-letter changes.

**In DREAMON.** `GN-M3`.

---

## Part 4 — CRISPR and why safety is the hard part

### CRISPR / Cas9

**Plain words.** Molecular scissors that can be aimed at a chosen 20-letter
address in the genome and cut there.

### Guide RNA (gRNA)

**Plain words.** The 20-letter address itself — a short piece of RNA that
matches the target and leads the scissors to it.

**In DREAMON.** `features/crispr/` ranks candidate guides.

### PAM (and SpCas9 NGG)

**Plain words.** Cas9 cannot cut just anywhere. It needs a short signpost
immediately next to the target — the **P**rotospacer **A**djacent **M**otif.
For the common SpCas9 enzyme the PAM is `NGG`: any letter, then two Gs.

**Why it matters.** The PAM constrains where you can cut at all. Finding every
PAM is step one of guide design.

**In DREAMON.** `find_pam_sites()` — **5,595** NGG sites in the real 34 kb cat
locus, scanned on both strands. That is the sheet's *"quantitative PAM
discovery"*.

### Off-target — **the safety problem the sheet cares most about**

**Plain words.** The same 20 letters, or something close enough to fool the
enzyme, may appear elsewhere in the genome. The scissors cut there too, in a
place nobody intended.

**Why it matters.** An off-target cut can disable a gene the animal needs. In a
population of a few dozen individuals there is no margin for that. The sheet
makes this a **disqualifier**: *"Failing to flag planted high-off-target guides
with exact mismatch coordinates fails the off-target safety audit."*

**In DREAMON.** `scan_offtargets()` reports, per hit: position, strand, the
matched sequence, the PAM, the mismatch count, and **which positions mismatched**
(`CR-T2`). We recover **11 of 11** planted off-target sites at the exact
coordinates.

### Mismatch

**Plain words.** A position where the guide and the DNA disagree. Fewer
mismatches means a likelier unintended cut — so an off-target with 1 or 2
mismatches is dangerous, one with 5 usually is not.

**Important nuance for the demo.** Mismatches near the PAM (the "seed" region)
matter much more than ones far from it. Published aggregate scores discount
PAM-distal mismatches — which is why our aggregate score once rated a decoy
guide as *safe*. We added a rule: **any off-target at ≤2 mismatches forces HIGH
risk**, regardless of score. That took decoy detection from 0/2 to **2/2**.

### On-target efficiency

**Plain words.** How well a guide cuts where you *do* want it to. Separate from
off-target safety — a guide can be perfectly specific and simply not work.

**In DREAMON.** `CR-M5`. **Say "Doench-STYLE"**: it restates the published
model's *form* with every weight visible. It is not the published trained model
and is not calibrated to laboratory cutting.

### Multiplex / collision-free

**Plain words.** Multiplex means editing several sites in one go.
**Collision-free** means the chosen guides do not interfere — none targets
another's site, and none overlaps another's cut window.

**In DREAMON.** `CR-M4` — the minimal collision-free set.

---

## Part 5 — Population genetics

### Bottleneck (and "12-founder")

**Plain words.** A population crash so severe that only a handful of individuals
are left. Everything afterwards descends from those few.

**Why it matters.** The survivors carry only a fraction of the original genetic
variety, and it can never come back by itself. The sheet's **12-founder
scenario** is a deliberately brutal starting point.

### Heterozygosity (He) — **the number the benchmark is measured on**

**Plain words.** Every animal carries two copies of each gene, one per parent.
**Heterozygous** means the two copies differ; **homozygous** means they match.
Heterozygosity is the fraction of the population carrying two different copies.
**It is the standard measure of genetic variety. Higher is healthier.**

**Why it matters.** Variety is raw material. A population with none cannot adapt
to a new disease or a changing climate — every individual fails the same way.

**In DREAMON.** The population module tracks He per generation per arm. The
sheet requires the rescue plan to **beat random mating on heterozygosity**, and
ours does, on 5 seeds out of 5.

### Inbreeding coefficient (F)

**Plain words.** The probability that an individual's two copies of a gene are
identical *because they came from the same ancestor*. Zero means unrelated
parents; higher means a folded-in family tree. **Lower is healthier.**

**In DREAMON.** Computed from the pedigree:
`f(i,j) = ¼(f(s_i,s_j) + f(s_i,d_j) + f(d_i,s_j) + f(d_i,d_j))`, then
`F = 2·f(i,i) − 1`.

### Inbreeding depression

**Plain words.** The measurable harm that inbreeding causes — fewer cubs, weaker
cubs, more disease. In plain words, *the family tree folds in on itself.*

**Why it matters, and a real finding from our own build.** We set this to the
literature median (3.0 lethal equivalents) and **all four arms went extinct**,
every time. Instrumenting one trajectory showed a textbook extinction vortex:
census falling 12 → 9 → 6 → 4 → 2 while F climbed past 0.26. **That is the
single best thing you can show a judge**, because it is a finding that only
appeared when the model was run.

### Lethal equivalents

**Plain words.** A unit for how much hidden genetic damage a population carries
— roughly, how many fatal recessive problems each individual conceals.

### Effective population size (Ne)

**Plain words.** Not how many animals there are, but how many are *genetically*
contributing. A population of 100 where only 10 breed behaves like a population
of far fewer than 100.

**Why it matters.** Ne, not census size, determines how fast variety is lost.
Wright's formula `Ne = 4·Nm·Nf/(Nm+Nf)` shows that a skewed sex ratio
crushes Ne.

**In DREAMON.** We report the **harmonic mean of realised per-generation Ne** —
we originally used Ne derived from carrying capacity (120) while the population
actually sat near 10–70, which made the Wright–Fisher consistency check report
REVIEW. Fixing that was a real correction.

### Wright–Fisher model

**Plain words.** The standard textbook model of how gene variants drift in a
finite population across generations.

**In DREAMON.** `He(t) = He(0)·(1 − 1/(2Ne))^t` is used as a consistency check
against the simulation.

### Kinship / minimum-kinship pairing

**Plain words.** Kinship is how related two animals are. Minimum-kinship pairing
means choosing mates who are as unrelated as possible.

**Why it matters.** It is the cheapest real intervention available — no new
animals required, just better bookkeeping. It is how actual zoo studbooks work.

**In DREAMON.** Arm C.

### Extinction probability / quasi-extinction

**Plain words.** The fraction of simulated populations that died out.
**Quasi-extinction** is a threshold above zero — functionally doomed even if a
few animals remain — because a population of 3 is not coming back.

**Why run it many times.** One simulation is an anecdote. The sheet requires the
rescue plan to beat random mating on extinction probability, which only means
something across many replicates.

---

## Part 6 — Habitat and ecology

### Habitat Suitability Index (HSI)

**Plain words.** A 0-to-1 score for how liveable a patch of land is for a
species, from temperature, rainfall, elevation and cover.

**In DREAMON.** `features/habitat/`. Unsurveyed cells are **`"unknown"`, never
0** — a cell nobody visited is not a dead cell.

### Carrying capacity (K)

**Plain words.** The maximum number of animals the land can support.

**Why it matters — this is the coupling.** K is the ceiling on every rescue
plan. Perfect genetics cannot help if there is nowhere to put the animals.

**In DREAMON.** Habitat computes K and hands it to the population simulation.
**That hand-off is the novelty claim.**

### Connectivity and fragmentation

**Plain words.** Whether patches of habitat are joined up enough for animals to
move between them. Fragmentation is the breaking of one forest into islands.

**Why it matters.** Animals must move to breed. A fragmented network recreates
the inbreeding problem inside each island.

**In DREAMON.** `features/weaklinks/` finds the load-bearing patches using
articulation-point detection; `features/corridors/` finds the cheapest route to
reconnect two patches.

### Trophic levels and the ~10% rule

**Plain words.** Energy flows up the food chain: plants → herbivores →
predators. Roughly **10%** of the energy at one level reaches the next.

**Why it matters.** That single number is why large carnivores are always rare,
and why a small drop in rainfall costs you tigers out of proportion.

**In DREAMON.** `features/trophic/` — the **Miami model** (Lieth, 1975) for plant
productivity from temperature and rainfall, then prey, then predators.

> **Report this honestly.** Our amplification ratio is **0.9575** — *below* 1.
> Plant production falls faster than area (24.96% vs 23.1%), but prey-limited
> capacity falls slightly *slower*, because the cells lost are the
> low-productivity ones. **Do not pitch it as amplification.**

### Rewilding digital twin

**Plain words.** A simulated copy of a real landscape, detailed enough to test
an intervention before doing it for real.

### Ecosystem carbon

**Plain words.** How much carbon the vegetation holds. Links conservation to
climate policy, because intact forest is also stored carbon.

**In DREAMON.** `HA-M14` / `HA-M15`, HSI-weighted. **Explicitly not a
carbon-credit calculation** — it says so in the assumptions.

---

## Part 7 — The named datasets and tools

| Named on the sheet | What it is | Where we stand |
|---|---|---|
| **NCBI RefSeq** | The reference database of curated DNA sequences | ✅ mammoth and elephant MC1R |
| **Ensembl** | Another genome database, with its own stable IDs | ✅ tiger, lion, cat TRPV3 |
| **Zoonomia** | A 240-mammal alignment with **conservation tracks** showing which positions evolution has refused to change | ◐ local 3-felid proxy only |
| **IUCN Red List** | The authority on extinction risk (Vulnerable, Endangered, Critically Endangered) | ✅ status data |
| **GBIF** | Global biodiversity records: where a species has actually been seen | ✅ 2,117 real tiger records |
| **WorldClim** | Gridded global climate layers (BIO1 = mean temperature, BIO12 = rainfall) | ✅ 192 matched cells |
| **Biopython** | The standard Python biology toolkit | ✗ we wrote our own |
| **MAFFT / minimap2** | Standard sequence aligners | ✗ we wrote our own |
| **Cas-OFFinder** | The standard off-target search tool | ✗ our own k-mer index |
| **Doench scoring** | The published on-target efficiency model | ◐ declared-weight restatement |
| **msprime / SLiM** | Standard population-genetics simulators | ✗ our own Wright–Fisher |

**The honest line about the ✗ rows:** *"We implemented these ourselves so the
whole tool runs offline with no dependencies and every weight is visible on
screen. Where we did that, we measure the agreement against the standard tool
rather than asserting it."* That is Tasks D, E and F in
[`BACKEND_HARNESS.md`](BACKEND_HARNESS.md).

---

## Part 8 — Inclusion and exclusion criteria

### What the judge meant

Before you look at an answer, you must state **which data you will let in** and
**which you will leave out**, and why. Clinical trials publish these. Systematic
reviews publish these. Conservation breeding programmes publish these.

**The reason is simple:** if you decide what to exclude *after* seeing the
result, you can make almost any conclusion appear. Declaring the filter in
advance is what separates a measurement from a story.

### Where DREAMON already filters — silently

| Module | Included | Excluded |
|---|---|---|
| genomics | 60 – 200,000 nt; shares ≥1 12-mer | rare IUPAC codes; non-nucleotide characters |
| crispr | specificity above floor; no collision | **any guide with an off-target at ≤2 mismatches** |
| habitat | cells at or above the suitability threshold | unsurveyed cells, from *every* total |
| population | pairings under the kinship ceiling | pairings above it |

Every one of those is a defensible scientific choice. **None of them is visible
in a result.** A judge cannot see what was thrown away — that is the gap, and
Task A in the harness closes it.

### How to answer the question on stage

> *"Our inclusion criteria are stated before each run and reported with it: a
> sequence must be between 60 and 200,000 bases and share at least one 12-letter
> anchor with its partner, or it is not treated as an ortholog. Our exclusion
> criteria are reported with their counts: synonymous changes are separated out
> as neutral drift rather than discarded, columns that are mostly unread are
> excluded from variant calling, any guide with an off-target within two
> mismatches is excluded from the multiplex set however well it scores, and
> unsurveyed habitat cells are excluded from every area total rather than
> counted as zero. Each one is in the result with the number it removed, so you
> can see exactly what we did not look at."*

---

## Part 9 — The five things worth saying to a judge

1. **"The tiger came out closer to the lion than to the house cat — 98.386%
   against 97.834%. Nothing in our code knows what a lion is."** It recovered the
   family tree from the letters alone.

2. **"We proved the data is real by translating it."** DNA codes for protein. We
   translated our assembled sequence and matched it against the protein the
   database publishes *separately*. **100%, zero mismatches.** One fabricated
   letter would break that check.

3. **"The coupling is the point."** Genomics → CRISPR → habitat → population,
   every hand-off recorded. Genetics tools and habitat tools both exist; they do
   not talk to each other.

4. **"Our model found something we did not expect."** At the literature median
   for inbreeding depression, every arm went extinct — a textbook extinction
   vortex, F climbing past 0.26 as the census fell to 2. That appeared because
   the model was run, not because it was reasoned about.

5. **"Here is what it does not claim."** The CRISPR module is an audit, never an
   instruction. The scores rank guides and are not calibrated to laboratory
   cutting. The population model uses standard published equations but synthetic
   founders, because real studbook data is held by breeding programmes.

**The fifth one is not a weakness.** In a project about endangered species, it is
the reason a scientist would trust you with one.
