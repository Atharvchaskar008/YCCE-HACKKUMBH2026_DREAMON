# Real Biological & Environmental Input Datasets (`real_data/`)

This directory holds **real, publicly cited biological sequences and environmental/biodiversity datasets** integrated into DREAMON as an independent validation bundle—kept strictly separate from the synthetic planted-truth fixtures in `data/` so existing unit and benchmark tests remain untouched.

Every dataset below is cached locally for **100% offline stage execution** and can be reproduced or re-verified from public APIs.

---

## 1. Comparative Genomics & CRISPR Locus Sequences (Ensembl REST API)

Fetched via the official Ensembl REST API wrapper (`ensembl_database` skill, `https://rest.ensembl.org`) targeting the Handbook's **SDG-02 approved species** (*Panthera tigris*, *Panthera leo*, and *Felis catus* as the closest annotated felid living surrogate) at the thermoregulation gene **`TRPV3`** (transient receptor potential cation channel subfamily V member 3, HGNC:18084).

| File | Species / Role | Ensembl Stable ID & Assembly | Coordinates & Strand | Size | SHA-256 (16-char) | Protein Parity Check |
|---|---|---|---|---:|---|---|
| `real_data/genomics/panthera_tigris_TRPV3_cds.fasta` | **Amur Tiger** (*Panthera tigris altaica*, Endangered — target) | Gene `ENSPTIG00000019488`, Transcript `ENSPTIT00000027293.1` (`PanTig1.0`) | `KE721670.1:8327064-8357717` (strand `-1`, 17 exons) | `2,355 nt` | `ee3ba93ee49dc737` | 100% match to `ENSPTIP00000022856.1` (`784 aa`) |
| `real_data/genomics/panthera_leo_TRPV3_cds.fasta` | **African Lion** (*Panthera leo*, Vulnerable — close congener) | Gene `ENSPLOG00000009747`, Transcript `ENSPLOT00000015108.1` (`PanLeo1.0`) | `E2:34958092-34988510` (strand `+1`, 17 exons) | `2,376 nt` | `faebd1810af1664f` | 100% match to `ENSPLOP00000013622.1` (`791 aa`) |
| `real_data/genomics/felis_catus_TRPV3_cds.fasta` | **Domestic Cat** (*Felis catus*, living felid surrogate) | Gene `ENSFCTG00005025000`, Transcript `ENSFCTT00005071149.1` (`F.catus_Fca126_mat1.0`) | `E1:13556265-13586849` (strand `+1`, 18 exons / CDS) | `2,376 nt` | `d9827859794d988c` | 100% match to `ENSFCTP00005050538.1` (`791 aa`) |
| `real_data/crispr/felis_catus_TRPV3_locus.fasta` | **Domestic Cat** full `TRPV3` genomic locus (PAM & off-target scan) | `ENSFCTG00005025000.1` (`F.catus_Fca126_mat1.0`) | `chrE1:13553687-13588140` (`+1`) | `34,454 bp` | `6ecc1d573dab6fa9` | Full intronic + exonic DNA span |
| `real_data/crispr/panthera_leo_TRPV3_locus.fasta` | **African Lion** full `TRPV3` genomic locus (PAM & off-target scan) | `ENSPLOG00000009747.1` (`PanLeo1.0`) | `chrE2:34958092-34988510` (`+1`) | `30,419 bp` | `2f783fcbfd85928a` | Full intronic + exonic DNA span |
| `real_data/genomics/mammuthus_primigenius_MC1R_cds.fasta` | **Woolly Mammoth** (*Mammuthus primigenius*, Extinct — haplotype 2 `MC1R`) | NCBI GenBank `DQ648859.1` | `DQ648859.1:283..1236` (strand `+1`, single-exon CDS) | `954 nt` | `14938cfb50aee6dc` | 100% match to `ABG37011.1` (`317 aa`) |
| `real_data/genomics/elephas_maximus_MC1R_cds.fasta` | **Asian Elephant** (*Elephas maximus*, Endangered — living surrogate `MC1R`) | NCBI GenBank `DQ648866.1` | `DQ648866.1:1..954` (strand `+1`, single-exon CDS) | `954 nt` | `3d22dc79617b07fe` | 100% match to `ABG37018.1` (`317 aa`) |

### How the CDS Sequences Were Built & Verified
1. Queried `resolve-gene TRPV3` and `transcript-structure` in Ensembl to retrieve exact exon boundaries and canonical transcripts.
2. Fetched raw genomic DNA spans (`get-sequence`) across each gene region.
3. Spliced coding exons in strand order (reverse-complementing each `-1` strand exon for `PanTig1.0`) using `shared.bio.revcomp`, and asserted `shared.bio.translate(cds).rstrip("*") == official_ensembl_protein` (`ENSPTIP00000022856.1`, `ENSPLOP00000013622.1`, `ENSFCTP00005050538.1`) with **zero mismatches**.
4. Fetched the extinct Woolly Mammoth (`DQ648859.1`) and living Asian Elephant (`DQ648866.1`) `MC1R` GenBank records via NCBI E-utilities (`efetch`), extracted their complete single-exon coding sequences (`283..1236` and `1..954`), and verified `shared.bio.translate(cds).rstrip("*")` matches NCBI proteins `ABG37011.1` and `ABG37018.1` (`317 aa`) with zero mismatches.

---

## 2. Biodiversity & Spatial Climate Dataset (Central India *Panthera tigris* Landscape)

Built from **real public biodiversity occurrences, elevation rasters, and daily meteorological archive observations** across Central India (`20.0°–23.3° N, 77.0°–81.5° E`, covering the **Satpura–Melghat–Pench–Kanha–Tadoba** tiger landscape surrounding Nagpur/Vidarbha).

| File | Description | Source & Scope | Size / Shape | SHA-256 (16-char) |
|---|---|---|---|---|
| `real_data/habitat/gbif_tiger_central_india_sample.json` | Real *Panthera tigris* species occurrences (sample of 50 saved with GBIF keys, coordinates, stateProvince, year) | GBIF API v1 (`scientificName=Panthera tigris`, bbox `20.0–23.5°N, 77.0–81.5°E`) | `2,117` total occurrences in bbox (`300` fetched) | — |
| `real_data/habitat/central_india_tiger_climate_elev.csv` | Cell-by-cell table (`lat`, `lon`, elevation `m`, 2023 ERA5 mean temp `°C`, 2023 ERA5 precip `mm`, GBIF occurrence count, baseline & `+2.5 °C / −8%` HSI) | Open-Meteo Copernicus DEM + Open-Meteo ERA5 Daily Archive (`2023-01-01` to `2023-12-31`) + GBIF | `192` cells (`12 × 16` grid at `0.3°` ≈ `30 km` spacing) | — |
| `real_data/habitat/central_india_tiger_baseline_grid.json` | `custom_grid_json` formatted directly for `corridor` & `critical_habitat` | Derived deterministically from real ERA5, DEM, and GBIF inputs | `12 × 16` grid (`cell_km = 30.0`, `threshold = 0.5`) | `41846c67c08939ae` |
| `real_data/habitat/central_india_tiger_warmed_grid.json` | Same grid under **`+2.5 °C` warming and `−8%` annual precipitation** shock | Deterministic thermal-moisture perturbation of real 2023 cells | `12 × 16` grid (`cell_km = 30.0`, `threshold = 0.5`) | `e685bd6692518d16` |

### Measured Physical Parameter Ranges Across All 192 Real Cells
- **Elevation (Copernicus DEM):** `180.0 m` to `1,098.0 m`
- **2023 Annual Mean Temperature (ERA5):** `21.24 °C` to `27.55 °C`
- **2023 Annual Precipitation (ERA5):** `791.4 mm` to `2,045.2 mm`
- **Suitability model applied (`real_hsi`):**
  - Thermal niche response: $\exp\left(-0.5 \cdot \left(\frac{T - 24.5}{2.8}\right)^2\right)$
  - Moisture ramp: $\text{clip}\left(\frac{P - 850}{450}, 0, 1\right)$
  - Upland forest refuge factor: `1.0` for `elev >= 350 m`, `0.55` for `280–350 m`, `0.35` for `< 280 m`

---

### WorldClim comparison for the rewilding twin

[`worldclim_bio_central_india.csv`](habitat/worldclim_bio_central_india.csv)
contains 192 samples of BIO1 (annual mean °C) and BIO12 (annual precipitation
in mm) from [WorldClim 2.1](https://www.worldclim.org/data/worldclim21.html),
1970–2000 normals at 10 arc minutes. Credit Fick & Hijmans (2017),
[WorldClim 2](https://doi.org/10.1002/joc.5086).

To reproduce, download [the original GeoTIFF archive](https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip)
and run `python data/worldclim/extract.py wc2.1_10m_bio.zip` with Pillow installed.
The extractor checks the archive SHA-256 and samples the containing pixel at each
ERA5 latitude and longitude, using the east/south pixel on boundaries. No spatial
averaging or temperature rescaling is applied. The LF-normalized CSV SHA-256 is
`6361f9a04fb15da7ae8d4c29058d45738f899e53d7c07ef547324ffec911a45e`.

Use `climate_source` equal to `worldclim` or `era5` in a habitat payload.
Both use the same habitat response settings and approximate 30 km cell size.
These runs recompute suitability from climate and do not reuse the separate
upland-refuge HSI columns above. WC-M1 and WC-M2 report paired mean absolute
differences of 0.560 °C and 154.830 mm/year across 192 cells. Different time
periods, resolution and methods all affect these differences. This comparison
cannot establish the accuracy of either habitat scores or population estimates.

### Red List context

[`data/iucn/status.json`](../data/iucn/status.json) is a dated, manually curated
snapshot. Each record links its assessment DOI, identifies the taxon and lists
threats. Check the DOI and supplementary links before field use. The northern
white rhino category comes from the 2020 publication. Its assessment date is
unverified, so the trend is attributed separately to the 2008 subspecies record.
The thylacine example uses a dated 2008 assessment and links the later 2016
record. Extinction has no living population trend.

Pass `species_id` equal to `tiger`, `vaquita`, `great-indian-bustard`,
`northern-white-rhino` or `thylacine-demo` to habitat or trophic. The Central
India grids default to tiger and synthetic runs have no default species.
Species context adds dated warnings only. The terrestrial food chain is
unsuitable for marine species and is not calibrated for any of these taxa.

## 3. Reproducibility & Validation Runner

- **Script:** `real_data/run_real_tests.py` (writes full JSON report to `real_data/real_test_results.json`)
- **Automated Pytest Suite:** `tests/test_real_data.py`

```bash
python real_data/run_real_tests.py
python -m pytest -q tests/test_real_data.py
```

---

## 4. Extinct-species Ortholog Pair (NCBI GenBank) — Thylacine and its Living Surrogate

The problem statement is titled for endangered **and extinct** species and names
the **Thylacine** and the **Fat-tailed Dunnart** by name. This pair closes that.

| File | Species / Role | Accession | Region | Size | SHA-256 (16) | Protein Parity Check |
|---|---|---|---|---:|---|---|
| `real_data/genomics/thylacinus_cynocephalus_CYTB_cds.fasta` | **Thylacine (Tasmanian tiger)** (*Thylacinus cynocephalus*) — **EXTINCT since 1936** - target | GenBank `M99452.1` | mitochondrial CYTB, complete cds | `1,146 nt` | `9c44a25ff1bbad60` | 100% match to `AAB40876.1` (`381 aa`) |
| `real_data/genomics/sminthopsis_crassicaudata_CYTB_cds.fasta` | **Fat-tailed dunnart** (*Sminthopsis crassicaudata*) — Least Concern - closest living dasyurid surrogate | GenBank `M99463.1` | mitochondrial CYTB, complete cds | `1,146 nt` | `f8fee31d396d8bad` | 100% match to `AAB40872.1` (`381 aa`) |

Both sequences come from the same 1992 marsupial phylogenetics study, so they
are directly comparable: the same gene, sequenced by the same method.

### Why this pair is mitochondrial, and why that matters

Ancient and museum DNA is **overwhelmingly mitochondrial**. A cell carries
hundreds of copies of the mitochondrial genome against two of the nuclear one,
so mitochondrial DNA is what survives in a museum pelt or a bone. Any real
extinct-species work runs on it.

Mitochondria use a **different genetic code** (NCBI translation table 2). Four
codons differ from the nuclear table, and `TGA` is the dangerous one: a nuclear
STOP, but **tryptophan** in a mitochondrion. Translating this gene with the
nuclear table produces an intact 381-residue protein littered with **11 false
stop codons**, and the reading-frame search then locks onto a short spurious
frame.

`features/genomics` therefore **chooses the genetic code by measurement** - it
scores both tables on their own best reading frame and takes whichever yields
fewer in-frame stops - and reports the choice and the reason in citation
`GN-S0`. A nuclear pair is unaffected: ties resolve to the standard table, and
tiger against lion still reports exactly `98.386%` identity with 20
nonsynonymous and 9 synonymous changes.

### The biological check this pair provides

| Comparison | Identity | Nonsyn | Syn | Nonsyn/syn |
|---|---:|---:|---:|---:|
| Thylacine vs fat-tailed dunnart (CYTB, mitochondrial) | `81.874%` | `33` | `148` | **`0.223`** |
| Tiger vs lion (TRPV3, nuclear) | `98.386%` | `20` | `9` | `2.222` |

**Cytochrome b is one of the most conserved proteins in the mitochondrial
genome**, so most differences between two species must be silent - a
nonsynonymous/synonymous ratio **well below 1** is the signature of purifying
selection, and `0.223` is exactly that.

This is also a working regression test. Before the genetic code was selected
correctly, this same pair reported `122` nonsynonymous against `10` synonymous,
a ratio of `12.2` - backwards for this gene, and the signal that the reading
frame was wrong. `tests/test_genetic_code.py` now fails if that ratio ever rises
above 1 again.

### Reproduce

```bash
python -c "import urllib.request as u; print(u.urlopen('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=M99452.1&rettype=fasta&retmode=text').read().decode())"
python -m pytest -q tests/test_genetic_code.py
```

## 5. Zoonomia conservation evidence for nuclear coding sequences

The [Zoonomia project](https://zoonomiaproject.org/the-white-paper/) provides a
[241-placental-mammal alignment and basewise conservation track](https://genome.ucsc.edu/cgi-bin/hgTrackUi?db=hg38&g=cons241way).
We cached the [UCSC phyloP241wayBW bigWig](https://hgdownload.soe.ucsc.edu/goldenPath/hg38/cactus241way/cactus241way.phyloP.bw)
for the coding exons below on 2026-12-18 UTC. The reference assembly is human
GRCh38/hg38. The UCSC `ncbiRefSeqSelect` annotation timestamp is 2025-08-13T08:30:41.
Coordinates are zero-based and end-exclusive. The intervals span introns, but
only coding bases are stored.

| File | Gene and RefSeq transcript | hg38 CDS span and strand | Scored bases | Projected codons / local codons |
|---|---|---|---:|---|
| `real_data/constraint/phyloP241wayBW.json` | TRPV3 · `NM_145068.4` | `chr17:3513916-3554850` (−) | 2,373 | lion 786/792, cat 786/792, tiger 758/785 |
| Same file | MC1R · `NM_002386.4` | `chr16:89919258-89920212` (+) | 954 | Asian elephant 300/318, woolly mammoth 304/318 |

Cache SHA-256 (first 16 characters) `d8d144accf834a26`. Each locus stores a
chromosome and a map from coding exon start to an array in increasing genomic
order. Array offset zero is the first base at that coordinate. A missing score
is null. The source bigWig has no `chrM` chromosome, so the mitochondrial CYTB
records have no projection.

### Re-fetch and interpret the scores

Run `python scripts/cache_zoonomia.py` from the repository root with network
access. It queries [UCSC's API](https://api.genome.ucsc.edu/) for the RefSeq
exons, hg38 sequence and phyloP values. It sends only public reference
coordinates and track identifiers. Normal analyses run entirely offline.

The builder translates the spliced reference in transcript order and aligns
each local protein to it using Python's SequenceMatcher with autojunk disabled.
It retains identical blocks and equal-length internal replacements, leaving
length-changing blocks unmapped. Each stored triple gives the local codon
start, exclusive end and corresponding reference codon start. The lookup uses
the SHA-256 of the complete normalized local CDS. A FASTA header alone cannot
establish coverage.

GN-T4 lists the three reference positions in transcript order and reports the
mean of their signed phyloP scores when all three are available. This is a
projection through an ortholog, not a direct measurement in the animal or
a calibrated probability of functional impact. GN-M25 and GN-S13 identify the
source counts across all nonsynonymous changes. An uncovered codon uses the
local three-felid tier where available and otherwise reports `unknown`.
GN-T1 retains its original ranking so stored analyses remain comparable.
