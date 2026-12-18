# Member 2 — Ecological Rewilding Digital Twin

**Your rubric points: 20 (Population Genomics & Rewilding Fidelity) + a share of 15.**
**You own the weakest-scoring criterion we have.**

Read [SHARED-CONTRACT.md](SHARED-CONTRACT.md) once, then work only from this file.
Written 18 December 2026, 16:00 IST. Round at **17:00**. You have **one hour.**

---

## 1. Why you exist

The problem statement asks for:

> *"An ecological rewilding digital twin coupling recovery with habitat suitability
> and **trophic/carbon** modeling under warming."*

and the rubric scores:

> *"Accurate heterozygosity/inbreeding dynamics and **climate-aware ecological
> modeling**."*

**We have the habitat half and almost none of the trophic half.** Open
`features/habitat/feature.py` at line 226. The comment says *"trophic support and
carbon storage"*. The function under it computes HSI-weighted area and a carbon
tonnage — and **nothing else**. There is no prey base, no food web, no trophic
level. The comment is writing a cheque the code does not cash.

A judge who reads that line and then reads the function will notice. Your job is to
make the code match the claim.

## 2. The ecology, in plain terms — this is genuinely the right model

A tiger does not eat grass. It eats deer, and the deer eat plants. So the number of
tigers a forest can hold is **not** set by how pretty the habitat looks — it is set
by **how much prey the vegetation can feed**:

```
    plant productivity  ->  prey (deer, boar) biomass  ->  predator density
```

The standard ecological rule of thumb is **~10% energy transfer per trophic level**.
Roughly 10% of plant energy becomes herbivore biomass; roughly 10% of that supports
predators. That single number is why large carnivores are always rare, and it is why
a small drop in rainfall can cost you tigers out of proportion to the area lost.

**This is also the bit that makes our climate coupling bite.** Warming does not just
shrink the map. It shrinks the productivity of the ground that remains, which
shrinks the prey base, which shrinks how many predators the land can hold — *and
that number is the carrying capacity the population simulation runs inside.*

Right now that chain is one link long. You are going to make it three.

## 3. Your tasks, in strict priority order

> **If you only finish task A, you have closed the gap the examiner named.**
> Do them in order. Do not start B until A is committed and pushed.

### Task A — A real trophic layer *(target: 30 minutes)*

Create `features/trophic/feature.py` as a proper module with `run(payload)`, and
also expose the core function so `habitat` can import it.

**The chain to implement:**

1. **Net primary productivity (NPP) per cell** from temperature and rainfall.
   Use the **Miami model** — a real, published, two-limit formula:
   ```
   NPP_temp   = 3000 / (1 + exp(1.315 - 0.119 * T))      # T in Celsius
   NPP_precip = 3000 * (1 - exp(-0.000664 * P))          # P in mm/year
   NPP        = min(NPP_temp, NPP_precip)                # g dry matter / m2 / yr
   ```
   Cite it as the Miami model (Lieth, 1975). It is simple, it is real, and the
   two-limit structure is exactly why a hot-and-dry cell collapses.

2. **Herbivore biomass** = NPP x transfer efficiency x the fraction of the cell that
   is suitable habitat (your existing HSI). Expose the efficiency as a payload
   parameter with a default, and **cite the default**.

3. **Predator carrying capacity** = herbivore biomass x transfer efficiency,
   divided by what one predator needs per year.

4. **Run it twice** — baseline and warmed — and report the drop at each level.

**The metric that wins the point:** report the **amplification ratio** — the percent
drop in predator capacity divided by the percent drop in suitable area. If warming
removes 23% of the area but 35% of the tigers, that ratio is 1.5, and it is the
single most interesting number in the project. **Nobody else will have it.** Name it
clearly, e.g. `TR-M8 "Trophic amplification of habitat loss"`.

**Wire it in:** `features/habitat/feature.py` should call your function and put the
trophic-derived capacity into its `handoff`, so `population` inherits a carrying
capacity that reflects the food web rather than just the map. Coordinate with
Atharv before editing `habitat` if he is mid-change.

**Acceptance:**
- A warming shock reduces predator capacity by **more** than it reduces area
  (that is the amplification; if it does not, your chain is not coupled).
- Cells with unknown climate stay `"unknown"` and are excluded — **never counted as
  zero productivity**. A cell nobody surveyed is not a dead cell.
- Deterministic: same seed, same numbers.

---

### Task B — Real climate inputs *(target: 20 minutes)*

The examiner names **WorldClim** climate rasters. We used Open-Meteo ERA5 instead —
scientifically defensible, but not the named source, and a judge with the sheet in
front of them will notice the mismatch.

**Do the cheap, honest thing:** add WorldClim bioclimatic variables for the Central
India grid cells we already hold in `real_data/habitat/`. The two that matter are
**BIO1** (annual mean temperature) and **BIO12** (annual precipitation) — which are
exactly the two inputs the Miami model needs.

Save to `real_data/habitat/worldclim_bio_central_india.csv`, one row per existing
cell, and record provenance in `real_data/inputdata.md`: version, resolution, and
the extraction method.

**Then say this out loud in the round, because it is a strength:** we now have *two
independent climate sources* for the same 192 cells. If WorldClim and ERA5 broadly
agree, that is a genuine cross-validation of the habitat model. **Report the
agreement as a metric.** Disagreement is interesting too — report it either way,
and do not bury it.

---

### Task C — IUCN Red List status, if time remains *(target: 10 minutes)*

The examiner names IUCN. We currently have free-text status strings hardcoded in
`features/inspector/species_adapter.py` — not real data.

Add `data/iucn/status.json` with, per species: Red List category, population trend,
the assessment year, and the main documented threats. Record the source and
assessment id.

**Use it for something, do not just display it.** The obvious use: a species whose
IUCN trend is *decreasing* should surface a stronger warning in the result's
`limitations`, and the assessment year should be shown — a 2015 assessment is not
evidence about 2026.

---

## 4. What you must not do

- Do not touch `features/genomics/`, `features/crispr/`, `features/constraint/` —
  that is Member 1, and you will collide.
- Do not touch `web/` — Atharv is working there.
- Do not edit `shared/envelope.py`, `server.py` or `mcp_server.py` beyond
  registering your new module (say so in the group when you do).
- Do not break the existing 181 tests. Run them before you push.

## 5. The honesty line you must hold

Your model will produce a number like *"this landscape supports 34 tigers"*. That
number is a **modelled estimate from a published functional form**, not a census and
not a prediction. Put that in `limitations`, in those words.

The Miami model is a coarse global formula; 10% trophic transfer is a textbook rule
of thumb, not a measured value for Central India. **Say so.** A judge who hears you
volunteer the limitation trusts the number more, not less.

## 6. How to show it in the round

One sentence:

> *"Warming does not just shrink the map — it shrinks the productivity of what is
> left, which shrinks the prey base, which shrinks how many tigers the land can
> feed. We model that chain, and it amplifies: a 23% loss of area costs more than
> 23% of the carrying capacity. That amplified number is what our population
> simulation actually runs inside."*

Then show the three-level drop. That is the "climate-aware ecological modeling" the
rubric is asking for, and it is the difference between a map and a digital twin.
