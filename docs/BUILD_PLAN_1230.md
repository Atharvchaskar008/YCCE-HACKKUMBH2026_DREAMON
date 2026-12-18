# DREAMON — what is being built by 12:30

**Written for: my three teammates.** Read this first. It tells you what already
works, what I am finishing by 12:30, and exactly where you can add your own
feature without colliding with my files.

Last updated: 18 Dec 2026, 11:05 IST. Target: working build at 12:30, judging 14:00.

---

## 1. The problem in one paragraph

A species has bottlenecked to **12 surviving individuals**. Two clocks run at once.
*Genetic:* random mating inside 12 founders erodes heterozygosity (`He`), drives
inbreeding (`F`) up, and traps deleterious mutations — extinction becomes likely
within 50–100 generations. *Environmental:* even with better genetics, a **+2.5 °C**
warming shock shrinks suitable habitat and lowers carrying capacity `K`.

We are building a **pure-software conservation decision-support workbench**. It takes
unseen DNA (FASTA) and a climate stress live, runs real computation — no hardcoded
answers, no LLM arithmetic — and answers four questions:

| Question | Module | Rubric |
|---|---|---|
| Which cross-species DNA differences are *functional* vs neutral noise? | `genomics` | 30 |
| Which multiplex CRISPR guides are genome-safe? Catch planted decoys with exact coordinates. | `crispr` | 25 |
| Does optimal pairing + rescue actually beat random mating over 50+ generations under +2.5 °C? | `population` + `habitat` | 20 |
| How fast and reproducible are the algorithms? | `scripts/benchmark.py`, `run_eval.py` | 15 |
| Is the scientific UI clean and auditable? | `web/` | 10 |

---

## 2. How the four stages couple

```
Unseen ortholog FASTA pair  +  surrogate genome FASTA  +  climate params (+2.5 C)
   |
   v
[1] features/genomics/    k-mer anchor -> banded Needleman-Wunsch -> 6-frame codon scan
   |                      separates FIXED NONSYNONYMOUS edits from synonymous drift
   |                      hands over: candidate loci + healthy donor alleles
   v
[2] features/crispr/      PAM scan -> on-target score -> k-mer off-target index (0-4 mm)
   |                      exact coordinates, strand, mismatch offsets; flags decoys
   |                      hands over: multiplex set, rescue efficiency, off-target penalty
   v
[3] features/habitat/     spatial HSI grid baseline vs +2.5 C, fragmentation, trophic carbon
   |                      hands over: K_baseline, K_warmed, thermal survival stress
   v
[4] features/population/  12 founders, 50-100 generations, paired Monte Carlo, four arms:
                          (A) random mating        <- mandatory baseline
                          (B) optimal min-kinship pairing
                          (C) B + CRISPR allele rescue (carrying the off-target penalty)
                          (D) C + 2.5 C shock and habitat K (coupled from [3])
```

Every stage writes a `dreamon.result.v1` envelope: SHA-256 `inputs_digest`, fixed
seed, metrics, tables, charts, **citations**, assumptions, limitations, gates.

---

## 3. Status at 11:05 — verified running on disk

**Working and measured (not claims — these numbers came out of actual runs):**

- `server.py` — local `ThreadingHTTPServer` on `127.0.0.1:8765`, five modules
  registered, immutable runs persisted to `.runs/*.json`, deterministic grounded
  Q&A at `POST /api/ask` with no LLM.
- `shared/envelope.py` — v2 contract. A gate may only claim `met` if it carries an
  `evidence` string; the server refuses the publish otherwise.
- `shared/bio.py` — FASTA parsing, translation, 6-frame ORF, k-mer index, banded
  and naive Needleman-Wunsch. **Measured: banded is 5.8x faster than naive and
  returns a byte-identical alignment.**
- `features/genomics/` — **recovers 12/12 planted nonsynonymous loci at exact nt
  coordinates**, separates 35 synonymous drift changes, 94.57% identity, Ti/Tv 1.097.
- `features/crispr/` — 7,519 NGG sites in 60 kb; **rediscovers 11/11 planted
  off-target sites at exact coordinates** and flags **2/2 decoy guides HIGH risk**
  with per-position mismatch offsets.
- `features/population/` — four arms running. **Measured at seed 20260101:**
  extinction risk 60.0% (A, random) -> 10.0% (B, pairing) -> 0.0% (C, rescue) ->
  27.5% (D, +2.5 C). He 0.4124 -> 0.6198 -> 0.7759. All three mandatory pass/fail
  gates PASS.
- `features/habitat/` — spatial grid, +2.5 °C stress removes 24.5% of suitable area.
  Unsurveyed cells stay **unknown (hatched)**, never faked as 0.
- `web/` — light/dark shell, evidence citation drawer, SVG line/bar/grid renderer.
- `data/` + `scripts/make_fixtures.py` — cached offline fixtures with **planted
  ground truth** so nothing needs the network during the demo.

**Honest note on `data/`:** those FASTA files are **synthetic with planted truth**,
generated deterministically — they are *not* NCBI downloads, and nothing in the repo
claims they are. That is deliberate: planted truth is what makes the audit provable.
The engines are input-agnostic, so a judge's real FASTA upload runs identically.

---

## 4. What I am finishing between 11:05 and 12:30

| # | Item | Why it matters |
|---|---|---|
| 1 | Fix Wright-Fisher check to use **realised** Ne, not K-based Ne | current check reports REVIEW because Ne is wrong, not because the model is |
| 2 | Speed up `He` computation (bincount instead of `np.unique` per locus) | 19s per run is too slow to demo live |
| 3 | Upgrade `habitat`: HSI naming, fragmentation/connectivity, trophic carbon, `K_baseline` vs `K_warmed` | completes the 20-pt ecological twin |
| 4 | `features/pipeline/` — one-click coupled run across all four stages | the end-to-end story judges actually watch |
| 5 | `panel.js` for `genomics`, `crispr`, `pipeline` | the three new modules need UI |
| 6 | `run_eval.py` — one-command CLI evaluator | Handbook p. 6 / p. 44 requirement |
| 7 | `scripts/benchmark.py` — naive vs indexed timing + planted audits | the 15 benchmark points |
| 8 | `tests/` — unit, integration, negative, repeatability | every pass/fail gate asserted |
| 9 | `EVAL_REPORT.md` with **real measured numbers** | one page, no invented figures |
| 10 | `README.md`, `docs/DECISIONS.md` | why each engineering choice was made |

---

## 5. Where YOU can add a feature without touching my files

I own: `server.py`, `shared/`, `web/`, `scripts/`, `run_eval.py`, root docs, and the
five `features/*/` modules listed above.

**To add your own module, you only create new files.** The server auto-discovers any
module that follows the contract. You never edit mine.

```
features/<your-id>/feature.py    def run(payload: dict) -> dict
features/<your-id>/panel.js      export renderForm(host) -> readInputs
                                 export renderResult(host, result)
tests/<your-id>/                 your tests
docs/<your-id>/EXPLAIN.md        your write-up
data/<your-id>/                  your fixtures
```

Then add one line to `FEATURES` in `server.py` — **tell me and I will add it**, so we
never conflict on that file.

### The contract your `run()` must satisfy

Return a dict with: `title`, `headline`, `metrics`, `tables`, `charts`, `citations`
(**required, non-empty**), `assumptions`, `limitations`, `gates`. Full shapes and
examples: `docs/dreamon/harness/CONTRACT.md`.

Three rules that are graded and that I will check in review:

1. **Determinism.** Seed every RNG from `payload["seed"]`. Same input, same bytes out.
2. **Unknown is not zero.** A cell you could not compute is the string `"unknown"`,
   never `0`, never `""`, never `null`.
3. **Every metric cites.** `"cites": ["XX-S1"]` pointing at a citation you emitted.
   Judges click these.

### Good feature ideas that fit the rubric and collide with nothing

| Idea | Module id | Why it scores |
|---|---|---|
| **Corridor / connectivity planner** — least-cost paths between habitat patches | `corridor` | extends the 20-pt ecological twin; consumes habitat's grid |
| **Studbook importer & pedigree viewer** — load a real studbook CSV, compute kinship, validate against our simulated kinship | `studbook` | makes the population module auditable against real records |
| **Primer / amplicon validator** — check that a proposed edit site is PCR-verifiable | `primers` | directly supports the CRISPR stage with lab realism |
| **Disease-risk / MHC diversity panel** — diversity at immune loci as a separate axis | `immunity` | a genuinely distinct scientific angle |

Pick one, own it end to end: input -> backend -> UI -> tests -> your own
`docs/<id>/EXPLAIN.md` so you can explain it to the judge yourself.

### What you must not do

- Do not edit another owner's files.
- Do not produce a number without showing where it came from.
- Do not claim a gate is `met` without a test that proves it — the envelope rejects it.
- Do not add a network call, an API key, a pip install, or a CDN script tag.

---

## 6. How to run it

```bash
python server.py            # then open http://127.0.0.1:8765
python run_eval.py --help   # one-command CLI evaluator
python -m pytest tests/ -q  # the gate tests
python scripts/benchmark.py # timing and planted-truth audits
```

---

## 7. What each of us says to the judge

Every owner writes their own `docs/<id>/EXPLAIN.md` covering: the problem in plain
English, the method chosen and what you rejected, your files and symbols, the data
flow, your assumptions, your tests **with real outcomes**, known limitations, one
thing that failed and what you did about it, and five questions you expect a judge
to ask. Twenty seconds of speaking each — but it has to be *your* module.
