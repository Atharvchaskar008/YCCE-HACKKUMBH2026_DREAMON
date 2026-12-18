# DREAMON as an MCP server

**What data it runs on today, and how adding data makes it better.**

Written in plain English. No biology background assumed.
Status: **built, tested and working** — `mcp_server.py`, 21 passing tests.

---

## 1. What this is, in one paragraph

A forest or wildlife department already has staff who ask questions in ordinary
language: *"if it warms by 2.5 degrees, does bringing in six unrelated tigers actually stop
this population dying out?"* Today someone has to open the dashboard and drive it by hand.

**MCP (Model Context Protocol) lets an AI assistant inside the department call DREAMON
directly.** The assistant decides *what to ask*. DREAMON decides *what is true*. The assistant
receives the same audited result object the dashboard renders — the figures, the citations, the
scientific checks with their evidence, the limitations, and a fingerprint of the exact inputs.

### The one line that matters

> **The assistant cannot invent a number, because it never computes one.**

If an assistant connected to this server states a figure, that figure came out of
`features/<module>/feature.py` and can be reproduced by anyone with the same seed. This is not a
promise about how the model behaves — it is a property of where the arithmetic happens.

### Why a department specifically wants it

| | Without MCP | With MCP |
|---|---|---|
| **Who computes** | A general AI estimates from memory, or a person drives a UI | DREAMON computes; the assistant only asks and relays |
| **Can you check it?** | No — you get prose | Yes — every answer carries a `run_id` you can re-open |
| **Where does the data go** | A cloud assistant may see sensitive coordinates | Runs on the department's own machine; **no outbound call** |
| **Reproducible** | No | Same seed and inputs give the same fingerprint, always |

Endangered-species location data is genuinely sensitive — published tiger coordinates have been
used by poachers. **This server makes no outbound network call for any scientific result.** The
only optional network path in the whole project is the plain-English narration, and even that
is handed figures that were already computed and is checked against them afterwards.

---

## 2. What it exposes

### Nine tools

| Tool | Plain-English question it answers | Module behind it |
|---|---|---|
| `compare_orthologs` | What is genetically different between the endangered animal and a healthy relative? | `features/genomics/` |
| `audit_crispr_offtargets` | If someone proposed a genetic repair, where could it cut by mistake? | `features/crispr/` |
| `simulate_habitat_warming` | Where could this species still live, now and after warming? | `features/habitat/` |
| `find_habitat_weaklinks` | Which single patch, if lost, splits the network in two? | `features/weaklinks/` |
| `plan_wildlife_corridors` | What is the cheapest land to restore to reconnect two forests? | `features/corridors/` |
| `optimize_population_rescue` | Which rescue plan leaves the most animals alive in 100 years? | `features/population/` |
| `run_coupled_rescue_pipeline` | Run the whole chain, each stage feeding the next | `features/pipeline/` |
| `explain_run` | Explain this result to a non-biologist | `shared/narrate.py` |
| `list_runs` | What has been computed on this machine? | the run store |

### Five kinds of citable resource

- `dreamon://contract` — what a DREAMON result guarantees, and which modules are built
- `dreamon://datasets/real` — every real dataset with its accession numbers and checks
- `dreamon://datasets/real/results` — what the engines measured on that real data
- `dreamon://evaluation` — accuracy on planted truth, benchmarks, and the honest gaps
- `dreamon://runs/{run_id}` — any saved run, unchanged, as evidence

### How it is built

**Standard library only.** It speaks MCP over stdio as line-delimited JSON-RPC 2.0 using nothing
but Python's standard library. No SDK, no install, no package to approve. A department can run
it on an air-gapped machine with a bare Python.

**It does not fork the science.** Every tool imports the module registry, loader and run store
*from `server.py` itself* rather than copying them. There is exactly one definition of what a
DREAMON run is, so the web dashboard, the CLI evaluator and this server cannot drift apart. A
test asserts that a run made over MCP produces the same `inputs_digest` as the same run made
directly — if the two front doors ever disagreed about a figure, the suite fails.

**Nothing was replaced.** `server.py`, `web/` and `run_eval.py` are untouched. The web dashboard
stays the thing you demonstrate. This is an additional front door onto the same building.

```bash
python mcp_server.py        # speaks MCP on stdin/stdout
```

```json
{"mcpServers": {"dreamon": {"command": "python",
                            "args": ["C:/path/to/YCCE FINAL/mcp_server.py"]}}}
```

---

## 3. Which data the MCP runs on **today**

This is the question to be precise about, because it is the one a mentor will press.

### Real data — in `real_data/`

**Real DNA, from Ensembl.** The gene is **TRPV3**, involved in how a mammal senses heat —
directly relevant to a species facing a warming climate.

| Animal | Role | What we hold | Ensembl gene |
|---|---|---|---|
| **Amur tiger** (*Panthera tigris*) | Endangered — the target | 2,355 letters of coding DNA | `ENSPTIG00000019488` |
| **African lion** (*Panthera leo*) | Vulnerable — close relative | 2,376 letters + 30,419 bp locus | `ENSPLOG00000009747` |
| **Domestic cat** (*Felis catus*) | Healthy reference | 2,376 letters + 34,454 bp locus | `ENSFCTG00005025000` |

> **The check that proves it is genuine.** DNA codes for protein. We translated our assembled
> coding sequence and compared it against the protein Ensembl publishes *separately*. **All
> three matched 100%, zero mismatches.** One fabricated or mis-assembled letter breaks that
> check. This is the strongest single answer to "is your data real?"

**Real landscape.** A **192-cell grid** over the Central India tiger landscape — Satpura,
Melghat, Pench, Kanha and Tadoba, the forests around Nagpur — at ~30 km spacing:

- **2,117** real *Panthera tigris* occurrence records from **GBIF**
- Real elevation from the **Copernicus DEM**: 180 m to 1,098 m
- Real **ERA5 2023** daily climate: 21.24–27.55 °C annual mean, 791–2,045 mm rainfall

### Synthetic data — in `data/`, and it is not a shortcut

Sequences with **deliberately planted errors**: 12 protein-changing mutations and 11 off-target
CRISPR sites. This is the **accuracy test rig**.

- **12 / 12** planted protein-changing mutations recovered
- **11 / 11** planted off-target sites found, at the exact coordinates

**You cannot measure accuracy on real data, because on real data nobody knows the right
answer.** The synthetic set proves the engine is correct; the real set proves it works on the
real world. Say it in that order and it is a methodology strength rather than a weakness.

### What each tool actually has behind it right now

| Tool | Real data available? | Honest status |
|---|---|---|
| `compare_orthologs` | ✅ 3 real felid orthologs | **Real and verified** |
| `audit_crispr_offtargets` | ✅ 2 real genomic loci (34 kb, 30 kb) | **Real sequence**; the *scores* are declared-weight reimplementations, not calibrated to lab cutting |
| `simulate_habitat_warming` | ✅ real 192-cell Central India grid | **Real inputs**; the suitability model is a published functional form, not fitted to tiger data |
| `find_habitat_weaklinks` | ✅ runs on the same real grid | **Real inputs**; the graph algorithm is exact |
| `plan_wildlife_corridors` | ✅ runs on the same real grid | **Real inputs**; route costs are relative, not a construction estimate |
| `optimize_population_rescue` | ❌ **synthetic founders** | **The honest gap.** The genetics equations are standard and correct, but the starting population is not a real one |
| `run_coupled_rescue_pipeline` | ◐ real genomics + habitat, synthetic population | Real where the stages are real |

**Do not hide that last row. Lead with it.** "Our habitat and genomics stages run on real
published data; our population stage uses standard published equations but synthetic founders,
because real studbook data is held by breeding programmes and we would need a department
relationship to get it." That sentence makes a mentor trust everything else you said.

---

## 4. How adding data makes the MCP better

### The architectural point that makes this cheap

**Every tool is input-agnostic.** Nothing in the code knows what a tiger is. `compare_orthologs`
aligns any two FASTA sequences; `simulate_habitat_warming` scores any grid in the standard
format. **Adding data requires no code change at all** — a new dataset is a file plus a
provenance note, and the engines handle it on the identical code path.

This is why the MCP gets better by feeding it, not by rewriting it. It is also why a department
can add its own confidential data without us ever seeing it.

### The order to add things in

Ranked by **value per unit of effort**. The first two are cheap and make the MCP visibly more
capable; the last two are what turn it from a prototype into an instrument.

#### Tier 1 — Breadth: more species pairs *(cheap, high value, do first)*

Cache more endangered/relative ortholog pairs so the assistant can answer "compare the Asiatic
lion to the African lion" without a download. Candidates with good Ensembl coverage and genuine
Indian conservation relevance:

| Pair | Why |
|---|---|
| **Asiatic lion** vs African lion | Gir population, ~670 animals, famously bottlenecked — the textbook Indian genetic-rescue case |
| **Snow leopard** vs domestic cat | Himalayan, climate-vulnerable, cold-adapted |
| **Red panda** vs relatives | Eastern Himalaya, severely fragmented habitat |
| **Great Indian Bustard** vs relatives | Fewer than 150 left — the most urgent Indian case |

- **Effort:** a few KB of FASTA per pair, plus its accession numbers and the protein-parity check
- **Effect:** the MCP stops being a one-species demo and becomes a comparative instrument

#### Tier 2 — Depth: more genes per species *(cheap, high value)*

TRPV3 is one thermoregulation gene. Add other functional systems:

- **MHC / immune genes** — disease resistance, which is what usually kills a small population
- **Olfactory receptors** — a large gene family, so a strong signal of overall genome decay
- **Metabolic genes** — adaptation to a changing food supply

- **Effect:** the assistant can answer *"which functional system is most degraded?"* rather
  than only *"how different is this one gene?"* That is a conservation question, not a
  bioinformatics one.

#### Tier 3 — Real pedigrees and real genotypes *(harder, and the biggest credibility jump)*

**This closes the honest gap in the table above.** The population simulator currently starts
from synthetic founders. Give it:

- **Studbook / pedigree records** from a breeding programme — who is related to whom
- **A measured genotype panel** (microsatellites or SNPs) — actual measured genetic variety

- **Effort:** needs a relationship with a zoo breeding programme, a forest department or the
  NTCA. Data is often restricted — which is precisely why an **on-premise MCP server** is the
  right delivery mechanism.
- **Effect:** the simulation stops being *illustrative* and becomes *fitted to a real
  population*. This single change moves the strongest claim from "our equations are standard"
  to "our prediction is about your actual animals."

#### Tier 4 — Validation data: close the loop *(the thing that proves skill)*

Everything above makes the tool wider. This makes it **testable**.

- **GBIF occurrences by year** → check whether the habitat model's predicted range contraction
  matches the contraction that was actually observed. Right now the habitat model is a
  reasonable hypothesis; with a time series it acquires **measured skill**.
- **Published off-target assays** (GUIDE-seq, CIRCLE-seq) → let the CRISPR scores be
  *calibrated* instead of declared-weight reimplementations. This is the other honest gap.

- **Effect:** you stop saying "our model is principled" and start saying "our model was tested
  against what actually happened, and here is the error." That is the difference between a
  student project and an instrument.

### What to say when asked "so how does it scale?"

> "Adding data needs no code change — nothing in the engines knows what species it is looking
> at. A new ortholog pair is a file and a provenance note. The expensive part is not software,
> it is **access**: real pedigrees and real genotype panels are held by breeding programmes, and
> getting them needs a department relationship. That is exactly why we built this as an
> on-premise MCP server rather than a cloud service — a department can add its confidential data
> without it ever leaving their machine."

---

## 5. What this does **not** do

Say these before you are asked.

- **It does not tell anyone to edit a genome.** `audit_crispr_offtargets` is a safety audit; it
  reports where a *proposed* guide could cut by mistake. The scores rank guides; they do not
  predict real-world cutting efficiency, and the tool's own description says so to the assistant.
- **It is not a validated predictor.** It explores scenarios. It should inform a conversation
  between conservation scientists, not replace one.
- **The population stage is not fitted to a real population** — see Tier 3.
- **An MCP client could still misquote a result.** The server hands over the limitations with
  every result and instructs the assistant to quote them, but it cannot force it to. The
  defence is the `run_id`: any figure can be re-opened and checked against the saved run.

---

## 6. For the pitch

The sequence that works:

1. **The problem** — two clocks, genetic and habitat, and almost no tool looks at both.
2. **The data is real and checkable** — Ensembl accessions, 100% protein parity, 2,117 GBIF
   records on real ERA5 climate.
3. **The coupling is the novelty** — genomics feeds CRISPR feeds habitat feeds population, and
   every hand-off is recorded.
4. **MCP is the delivery** — a department asks in plain language, Python computes, and the
   answer arrives with its evidence attached. The assistant cannot invent a number.
5. **The limits** — the population stage needs real studbook data, the CRISPR scores need real
   assays, and we know exactly which data would close each gap.

Point 5 is not a weakness in a pitch about endangered species. **It is the reason a scientist
would trust you with one.**
