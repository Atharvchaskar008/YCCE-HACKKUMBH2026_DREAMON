# Real Biological & Environmental Output Report (`real_data/`)

All outputs below were computed dynamically by running DREAMON's actual engines against the real datasets in `real_data/` (`seed = 42`, `replicates = 20`) via:

```bash
python real_data/run_real_tests.py
python -m pytest -q tests/test_real_data.py
```

Raw structured output is stored in `real_data/real_test_results.json` (total wall time: **9.63 s**; `pytest tests/test_real_data.py`: **3 passed in 12.97 s**).

---

## 1. Comparative Genomics (`features/genomics/`) — Real Ensembl `TRPV3` Orthologs

| Metric | Tiger vs. Lion (`PanTig1.0` vs. `PanLeo1.0`) | Tiger vs. Domestic Cat (`PanTig1.0` vs. `F.catus_Fca126_mat1.0`) |
|---|---:|---:|
| **Sequence identity (`GN-M1`)** | **98.386%** | **97.834%** |
| **Substitutions / SNPs (`GN-M2`)** | `38 sites` | `51 sites` |
| **Indel events (`GN-M3`)** | `16 events` | `16 events` |
| **Ti/Tv ratio (`GN-M4`)** | `0.52` | `0.70` |
| **Fixed nonsynonymous edits (`GN-M5`)** | `20 codons` | `21 codons` |
| **Synonymous drift (`GN-M6`)** | `6 codons` | `18 codons` |
| **Nonsyn / syn ratio (`GN-M7`)** | `3.333` | `1.167` |
| **Alignment wall time (`GN-M8`)** | `2,337.2 ms` | `2,260.8 ms` |

**Biological sanity check passed:** *Panthera tigris* scores higher sequence identity (`98.386%` vs. `97.834%`) and fewer nucleotide substitutions (`38` vs. `51` SNPs) and fewer synonymous drift substitutions (`6` vs. `18`) against congener *Panthera leo* than against *Felis catus*.

**Top-ranked nonsynonymous candidate differences (Tiger vs. Cat & Tiger vs. Lion):**
- Codon `108` (`nt 324`): `AAG -> TCT` (`K->S`, `basic -> polar`, priority `1.75`)
- Codon `123` (`nt 369`): `TTT -> GGG` (`F->G`, `aromatic -> special`, priority `1.75`)
- Codon `121` (`nt 363`): `CGC -> GGG` (`R->G`, `basic -> special`, priority `1.50`)
- Codon `124` (`nt 372`): `GCA -> GGT` (`A->G`, `nonpolar -> special`, priority `1.50`)
- Codon `127` (`nt 381`): `TCA -> CCG` (`S->P`, `polar -> special`, priority `1.50`)

*(Note: Residues 108–127 correspond to the N-terminal region where Ensembl `PanTig1.0` `ENSPTIP00000022856.1` (`784 aa`) differs from the 7-aa longer `PanLeo1.0` / `F.catus_Fca126_mat1.0` `791 aa` annotation.)*

---

## 2. CRISPR Safety Audit (`features/crispr/`) — Real `34,454 bp` *Felis catus* `TRPV3` Locus

| Metric | Measured Output |
|---|---:|
| **NGG PAM sites discovered (`CR-M1`)** | `5,595 sites` |
| **Candidate guides evaluated (`CR-M2`)** | `8 guides` |
| **High-risk guides flagged (`CR-M3`)** | `0 guides` |
| **Minimal multiplex set size (`CR-M4`)** | `4 guides` |
| **Aggregate on-target score (`CR-M5`)** | `0.9778` |
| **Aggregate specificity (`CR-M6`)** | `1.0` |
| **Modelled rescue efficiency (`CR-M7`)** | `0.9778` |
| **Off-target fitness penalty (`CR-M8`)** | `0.0` |
| **Lossless k-mer scan time (`CR-M9`)** | `5.9 ms` |

**Top candidate guides selected from real `chrE1:13553687-13588140` sequence:**
`CCCTTTGCTGATAGGCCTTG`, `CCTTTGCTGATAGGCCTTGG`, `TATCTGGCCATAGGCCACTG`, `GAGAGAAGCTAAGGGCATGG` (each scoring `0.9778` on-target, specificity `1.0`, `LOW` risk within the scanned 34.4 kb locus).

---

## 3. Coupled 4-Stage Rescue Pipeline (`features/pipeline/`) — Real Sequences + `+2.5 °C` Shock

| Stage | Module | Key Measured Output | Value Handed Forward | Wall Time |
|---|---|---|---|---:|
| `1` | `genomics` | `97.834%` identity, `21` nonsynonymous | `deleterious_load = 21` | `1,852.4 ms` |
| `2` | `crispr` | `4` safe guides, `0` flagged `HIGH` | `rescue_efficiency = 0.9778`, `offtarget_penalty = 0.0` | `73.7 ms` |
| `3` | `habitat` | Effective $K$: `118 → 91` under `+2.5 °C` (`14.045 Mt C`) | `k_warmed = 91`, `thermal_stress = 0.0755` | `7.5 ms` |
| `4` | `population` | Extinction risk: **`100.0%` (random mating) → `0.0%` (pairing + rescue)**; retained $H_e = 0.7517$ | Final verdict | `2,926.9 ms` |
| — | **Total** | — | — | **`4,860.5 ms`** |

---

## 4. Central India *Panthera tigris* Connectivity & Corridors (`critical_habitat` & `corridor`)

### Critical Habitat / Bridge Detection (`features/critical_habitat/`, Tarjan $O(V+E)$)

| Metric | Baseline (2023 ERA5 + DEM) | `+2.5 °C` Warming & `−8%` Precip | Shift |
|---|---:|---:|---:|
| **Suitable cells (`CH-M1`)** | `104 cells` | `29 cells` | **−72.1%** |
| **Connected regions (`CH-M3`)** | `5 regions` | `12 regions` | `+7 fragments` |
| **Largest region (`CH-M4`)** | `85 cells` | `17 cells` | `−68 cells` |
| **Critical bridge locations (`CH-M2`)** | `12 cells` | `2 cells` | `−10` |
| **Tarjan runtime (`CH-M8`)** | `1.677 ms` | `0.1081 ms` | — |

**Top articulation bridge cells in Central India baseline:** `(1, 5)` (splitting `84` cells into `78 + 6`, `468` severed pairs), `(2, 6)` (`81 + 3`, `243` pairs), `(3, 2)` (`82 + 1 + 1`, `165` pairs).

### Wildlife Corridor Planning (`features/corridor/`, Dijkstra + Kruskal MST)

| Metric | Baseline | `+2.5 °C` Warming & `−8%` Precip |
|---|---:|---:|
| **Viable patches ≥ 3 cells (`CO-M1`)** | `3 patches` | `1 patch` |
| **MST corridor links (`CO-M2`)** | `2 links` (cells `(7,13)` and `(0,13)`) | `0 links` |
| **Protected land required (`CO-M3`)** | `1,800.0 km²` (at `30 km` cell scale) | `0.0 km²` |
| **Connectivity before → after (`CO-M4`)** | **`0.8173 → 0.9811`** | `0.5862 → 0.5862` |
| **Effective $K$ before → after (`CO-M5`)** | **`1,530 → 1,872` ind.** (`+342`) | `306 → 306` ind. |
| **Resistance savings vs. straight line (`CO-M6`)** | **`64.1%`** | `unknown` (< 2 viable patches) |
| **Dijkstra runtime (`CO-M8`)** | `3.8 ms` | `0.6 ms` |

**Ecological takeaway:** Under real 2023 Central India climate conditions, two targeted corridor restorations (`64.1%` cheaper in landscape resistance than straight-line corridors) lift connectivity from `0.8173` to `0.9811`. Under `+2.5 °C` and `−8%` rainfall, suitable cells collapse to `29` isolated uplands with only `1` viable multi-cell patch left—showing why early habitat & corridor protection must accompany genetic rescue.

---

## 5. FASTA Inspector Validation (`features/inspector/`)

- **Sequence:** `panthera_tigris_TRPV3_cds.fasta` (`2,355 nt`, `1` record, SHA-256 `026c61871dffe0a3`)
- **Base counts:** `A: 545 (23.14%)`, `T: 535 (22.72%)`, `G: 644 (27.35%)`, `C: 631 (26.79%)`
- **Composition:** `54.14% GC`, `45.86% AT`, `0` ambiguous IUPAC bases, Quality Tier: `High`.
