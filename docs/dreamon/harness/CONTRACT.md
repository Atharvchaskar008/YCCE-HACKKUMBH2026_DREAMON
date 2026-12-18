# DREAMON SHARED CONTRACT v1 (FROZEN)

Frozen at lead commit on `main`. Any change needs lead approval and a version bump
to `v2`; teammates never edit this file.

## 1. Stack choice and trade-off

**Chosen:** Python 3.12+ **standard library only** (`http.server`, `json`, `hashlib`,
`random`, `csv`, `math`, `statistics`), a single local HTTP server on loopback, and
plain browser **ES modules** (no bundler, no npm, no framework).

Local interpreter in this environment is **Python 3.14.0** (and 3.14.3 via `py -3`).
Stdlib-only code written for 3.12 runs unchanged; we pin nothing.

**Trade-off accepted:** we give up ecosystem convenience (numpy vectorisation,
pandas frames, scipy statistics, a charting library, React) and hand-write the
numerics and the SVG charts. We buy: zero install, zero network, zero build step,
no version drift between four machines on Windows, and a judge who can run
`python server.py` from a fresh clone in under 10 seconds. For a 3-hour build with
four people on four branches, merge safety and cold-start reproducibility beat
library power. Hand-written numerics are the known risk; every number is therefore
covered by a unit test with an asserted expected value.

**Hard bans (whole team):** no pip install, no MCP, no Docker, no cloud deploy, no
global install, no API key, no secret, no paid service, no CDN script tag, no
network call at runtime.

## 2. Ownership map

| Owner | Paths |
|---|---|
| **Lead** | `server.py`, `web/` (shell, shared CSS, navigation, evidence drawer, question box), `shared/` types, `scripts/`, `README.md`, `PROGRESS_REPORT.md`, `docs/DECISIONS.md`, `docs/lead/`, `EVAL_REPORT.md`, `docs/dreamon/harness/` |
| **MEMBER-1 — evidence** | `features/evidence/`, `tests/evidence/`, `evals/evidence/`, `docs/evidence/`, `fixtures/evidence/` |
| **MEMBER-2 — population** | `features/population/`, `tests/population/`, `evals/population/`, `docs/population/`, `fixtures/population/` |
| **MEMBER-3 — habitat** | `features/habitat/`, `tests/habitat/`, `evals/habitat/`, `docs/habitat/`, `fixtures/habitat/` |

**No owner edits another owner's files.** Not one line, not an import fix, not a
typo. If you need a change outside your paths, write the precise request in your
`docs/<id>/PROGRESS.md` and tell the lead.

## 3. Backend contract

Every feature provides `features/<id>/feature.py` with exactly this entry point:

```python
def run(payload: dict) -> dict:
    """Pure function. No I/O outside the repo, no network, no globals mutated."""
```

- Deterministic: same `payload` (including `payload["seed"]`) => byte-identical
  result, every time, on every machine. Seed every RNG with
  `random.Random(payload["seed"])`; never use module-level `random.*`.
- Raise `ValueError("human readable reason")` for bad input. The server turns that
  into a `dreamon.error.v1` with HTTP 400. Never return a half-result on bad input.
- Never print. Never read outside the repo. Never fabricate a number.

`run()` returns the **result body** (the server adds the envelope in §4.2):

```python
{
  "title": str,                 # e.g. "Source & data-quality report"
  "headline": str,              # one plain-English sentence of the finding
  "metrics": [Metric],          # see 4.3
  "tables":  [Table],           # see 4.4
  "charts":  [Chart],           # see 4.5
  "citations": [Citation],      # see 4.6  -- REQUIRED, non-empty
  "assumptions": [str],         # what you assumed, plainly
  "limitations": [str],         # what this cannot tell you
  "gates": [Gate],              # see 4.7
}
```

## 4. Versioned wire shapes

### 4.1 Request — `dreamon.request.v1`
`POST /api/run`
```json
{ "schema": "dreamon.request.v1",
  "feature": "evidence" | "population" | "habitat",
  "seed": 20260101,
  "payload": { }        /* feature-specific, documented in docs/<id>/EXPLAIN.md */ }
```
`seed` is an integer; the server copies it into `payload["seed"]` before calling
`run()`. Missing seed defaults to `20260101`.

### 4.2 Result — `dreamon.result.v1`
```json
{ "schema": "dreamon.result.v1",
  "run_id": "evidence-20261218T104501Z-3f9a1c",
  "feature": "evidence",
  "seed": 20260101,
  "started_utc": "2026-12-18T10:45:01Z",
  "duration_ms": 12,
  "inputs_digest": "sha256:ab12…",      /* digest of canonical request payload */
  "engine": "python-3.14.0",
  "title": "…", "headline": "…",
  "metrics": [], "tables": [], "charts": [],
  "citations": [], "assumptions": [], "limitations": [], "gates": [] }
```
A saved run is **immutable**. Re-running the same `feature` + `seed` + `payload`
must reproduce identical `metrics`, `tables`, `charts`, `citations` and
`inputs_digest`; only `run_id`, `started_utc` and `duration_ms` may differ.

### 4.3 Metric
```json
{ "id": "EV-M1", "label": "Records validated", "value": 184,
  "unit": "records", "kind": "count" | "ratio" | "index" | "risk" | "temperature",
  "note": "optional one-liner", "cites": ["EV-S1"] }
```
`value` is a number or a string. `cites` lists `Citation.id`s and is what makes the
number clickable in the evidence drawer. **Every metric must cite.**

Add `"volatile": true` **only** to a wall-clock timing (`"unit": "ms"`). A volatile
metric is excluded from the determinism contract in §4.2, because it measures the
machine rather than the result. It must never be used to hide a scientific number
that fails to reproduce; `tests/test_contract.py` asserts that every volatile
metric is a timing.

### 4.4 Table
```json
{ "id": "EV-T1", "label": "Excluded records",
  "columns": ["record_id", "reason", "source"],
  "rows": [["R-014", "missing coordinates", "EV-S1"]],
  "note": "optional" }
```
Unknown cell => the string `"unknown"`. Never `0`, never `""`, never `null`.
A real zero is the number `0`. This distinction is graded.

### 4.5 Chart
```json
{ "id": "EV-C1", "kind": "line" | "bar" | "grid",
  "label": "Heterozygosity over 50 generations",
  "x_label": "generation", "y_label": "He",
  "series": [ { "name": "baseline", "points": [[0, 0.41], [1, 0.40]] } ] }
```
`kind: "grid"` is for the habitat map: `series` is instead
`{ "name": "...", "cells": [[row, col, value|null]], "rows": n, "cols": n,
   "value_label": "suitability" }` where `null` means unknown (rendered hatched,
not as a loss). The shared renderer in `web/shared/charts.js` draws all three; you
do not write SVG.

### 4.6 Citation
```json
{ "id": "EV-S1", "kind": "input" | "file" | "record" | "computation" | "assumption" | "source",
  "label": "uploaded FASTA #1",
  "value": "sha256:9c1d… (4,312 bytes, 2 records)",
  "detail": "integrity and provenance only; sequence content not interpreted" }
```
ID prefix per feature: `EV-` evidence, `PO-` population, `HA-` habitat. IDs are
stable within a run and are the only thing the question box is allowed to quote.

### 4.7 Gate
```json
{ "id": "molecular-comparison", "state": "open",
  "reason": "no comparative genomics module built; this feature does not attempt it" }
```
`state` is `"open"` | `"partial"` | `"met"`. **`met` requires a test that proves
it.** Declaring `met` without a passing asserted test is a disqualifying
misrepresentation. The two project-level gates below stay `open` in every feature.

### 4.8 Fixture
`fixtures/<id>/<name>.json` — one file per saved scenario:
```json
{ "schema": "dreamon.fixture.v1", "name": "baseline-12-founders",
  "feature": "population", "seed": 20260101,
  "payload": { },
  "expect": { "metrics": { "PO-M1": 0.4127 } },   /* asserted in tests */
  "note": "why this scenario exists" }
```

## 5. Frontend contract

`features/<id>/panel.js`, an ES module with exactly two exports:

```js
// Build the input form inside `host` (an empty <div>).
// Return a function that reads the current inputs and returns the payload object.
export function renderForm(host) { /* … */ return function readInputs() { return {…}; }; }

// Render a dreamon.result.v1 into `host` (an empty <div>).
export function renderResult(host, result) { /* … */ }
```

- `readInputs()` must throw `new Error("reason")` for locally-invalid input.
- Import only from `../../web/shared/`. No CDN, no npm, no framework, no global CSS.
- Use shared helpers so the four panels look like one product:
  `import { field, numberField, fileField, button, note } from "../../web/shared/ui.js";`
  `import { drawChart } from "../../web/shared/charts.js";`
  `import { metricRow, dataTable, citeLink } from "../../web/shared/render.js";`
- The lead renders title, headline, metrics, citations, assumptions, limitations and
  gates **generically** from the envelope. `renderResult` is only for the
  feature-specific extras (your charts and tables in your preferred order). If you
  render nothing, the generic view still works — that is the safety net.

## 6. Scientific gates (PROJECT-LEVEL, STAY OPEN)

| Gate | State | Why |
|---|---|---|
| `molecular-comparison` | **open** | No comparative genomics module is built. Summaries, ingestion, file hashing, and imported third-party reports **do not** satisfy this gate. |
| `crispr-design-specificity` | **open** | Out of scope by team decision. We do **not** produce or optimise guide RNAs, edit recommendations, or off-target workflows. |

No file, UI string, doc, or demo line may claim full SDG-02 compliance, scientific
validation, or clinical/field readiness. This is a **prototype for conservation
staff**. A chatbot cannot supply scientific results: the question box answers only
from the selected run's measured facts.

## 7. Determinism and honesty rules

1. Fixed seeds everywhere; the seed is shown in the UI and in every export.
2. No tuning against unseen judge inputs. Tune against `fixtures/` only.
3. Report ties as ties and failures as failures. A scenario that does not beat
   baseline is written down as not beating baseline.
4. Uncertainty is reported as a paired-run range, not a single pretty number.
5. If you cannot compute it, the cell is `"unknown"` and the limitation is written.

## EXECUTE

Read this file top to bottom before writing code. Then confirm, in your own
`docs/<id>/PROGRESS.md`, these five lines:

```
CONTRACT v1 read: yes
My paths: features/<id>/, tests/<id>/, evals/<id>/, docs/<id>/, fixtures/<id>/
run(payload) -> dict with metrics/tables/charts/citations/assumptions/limitations/gates: yes
Seeded from payload["seed"] only: yes
Gates molecular-comparison and crispr-design-specificity reported open: yes
```

If any line would be false, stop and send the lead the exact blocker instead.
