# Team guide — add your own module to DREAMON

**Written for: my three teammates.** You do not need to understand my code to add a
feature. The server auto-discovers any module that follows one small contract, so
you only ever create **new files**. Nothing you write can break the demo.

---

## 1. First, run it

```bash
git pull
python server.py          # open http://127.0.0.1:8765
python -m pytest tests/ -q
```

Click through all five tabs. Click a citation chip (`GN-S4`) next to any number and
watch the evidence drawer jump to the formula behind it. That is the standard your
module has to meet.

---

## 2. Your two files

```
features/<your-id>/feature.py     def run(payload: dict) -> dict
features/<your-id>/panel.js       export renderForm(host) -> readInputs
                                  export renderResult(host, result)
```

Plus, as you go: `tests/<your-id>/`, `docs/<your-id>/EXPLAIN.md`, `data/<your-id>/`.

Then **message me the one line to add to `FEATURES` in `server.py`** — I add it, so
we never both edit that file.

### `feature.py` skeleton

```python
"""One sentence: what this module computes, and what it deliberately does not."""

def run(payload: dict) -> dict:
    seed = int(payload.get("seed", 20260101))
    n = payload.get("some_number")
    if n is None or not (1 <= float(n) <= 1000):
        raise ValueError(f"some_number must be 1..1000, got {n!r}")   # -> HTTP 400

    answer = 42.0      # your real computation here

    return {
        "title": "What this module is",
        "headline": "One plain-English sentence stating the finding.",
        "metrics": [
            {"id": "XX-M1", "label": "Thing measured", "value": answer,
             "unit": "units", "kind": "count", "note": "optional",
             "cites": ["XX-S1"]},
        ],
        "tables": [
            {"id": "XX-T1", "label": "Detail", "columns": ["a", "b"],
             "rows": [["x", 1]]},
        ],
        "charts": [
            {"id": "XX-C1", "kind": "line", "label": "Over time",
             "x_label": "step", "y_label": "value",
             "series": [{"name": "mine", "points": [[0, 1], [1, 2]]}]},
        ],
        "citations": [
            {"id": "XX-S1", "kind": "computation", "label": "How it was computed",
             "value": "answer = sum(x) / n",
             "detail": "Say what this assumes and where the inputs came from."},
        ],
        "assumptions": ["What you assumed, plainly."],
        "limitations": ["What this cannot tell you."],
        "gates": [],
    }
```

### `panel.js` skeleton

```js
import { numberField, note } from "../../web/shared/ui.js";
import { drawChart } from "../../web/shared/charts.js";
import { dataTable } from "../../web/shared/render.js";

const F = {};

export function renderForm(host) {
  F.some_number = numberField(host, "some_number", "Some number", 10,
    { min: 1, max: 1000, hint: "what this controls" });
  note(host.parentElement, "One line telling the judge what this module does.");

  return function readInputs() {
    const v = Number(F.some_number.value);
    if (!Number.isFinite(v)) throw new Error("some_number must be a number");
    return { some_number: v };
  };
}

export function renderResult(host, result) {
  for (const c of result.charts) drawChart(host, c);
  for (const t of result.tables) {
    const d = document.createElement("div");
    d.style.marginTop = "14px";
    dataTable(d, t);
    host.appendChild(d);
  }
}
```

Use `charts.js` for every chart — `kind` is `"line"`, `"bar"` or `"grid"`. Do not
write your own SVG and do not add a chart library.

---

## 3. The four rules that are graded

1. **Determinism.** Seed every RNG from `payload["seed"]`. Never `random.random()`
   at module level. Same input, same bytes out.
2. **Unknown is not zero.** A value you could not compute is the string
   `"unknown"` — never `0`, never `""`, never `null`. On a map it renders hatched.
   Judges check this specifically.
3. **Every metric cites.** `"cites": ["XX-S1"]` pointing at a citation you emitted.
   A test fails the build if a metric cites something that does not exist.
4. **A gate may only say `met` with evidence.** Put the measurement in the
   `evidence` field. `shared/envelope.py` rejects the run otherwise.

Use your own ID prefix so four modules can share one evidence drawer:
`GN-` genomics, `CR-` crispr, `PO-` population, `HA-` habitat, `PL-` pipeline.
Pick a free two-letter prefix and tell me.

---

## 4. Ideas that fit the rubric and collide with nothing

| Idea | id | Why it scores |
|---|---|---|
| **Corridor / connectivity planner** — least-cost paths between the habitat patches the twin already finds | `corridor` | extends the 20-pt ecological twin; consumes `habitat`'s grid directly |
| **Studbook importer** — load a real studbook CSV, compute pedigree kinship, validate it against our simulated kinship | `studbook` | makes the population module auditable against real records |
| **Primer / amplicon validator** — check a proposed edit site is PCR-verifiable | `primers` | adds lab realism to the CRISPR stage |
| **MHC / immune diversity panel** — diversity at immune loci as a separate axis from neutral He | `immunity` | a genuinely distinct scientific angle |

Own one end to end: input → backend → UI → tests → your own `EXPLAIN.md`.

---

## 5. Paste this into a fresh AI session to start

> I am adding a module to DREAMON, a conservation decision-support workbench at
> `<repo path>`. Read `docs/TEAM_GUIDE.md`, `docs/dreamon/harness/CONTRACT.md` and
> an existing module (`features/habitat/feature.py` plus `features/habitat/panel.js`)
> before writing anything.
>
> I own **only** these paths and must not edit any other file:
> `features/<MY-ID>/`, `tests/<MY-ID>/`, `docs/<MY-ID>/`, `data/<MY-ID>/`.
>
> Build `features/<MY-ID>/feature.py` with `run(payload: dict) -> dict` and
> `features/<MY-ID>/panel.js` exporting `renderForm(host)` (returning a
> `readInputs` function) and `renderResult(host, result)`, implementing:
> **\<ONE SENTENCE DESCRIBING YOUR FEATURE\>**.
>
> Hard requirements: Python 3.12+ standard library plus numpy only; no network call,
> no API key, no pip install, no CDN. Seed every RNG from `payload["seed"]` so the
> same input reproduces byte-identically. Any value you cannot compute is the string
> `"unknown"`, never 0. Every metric must carry `"cites"` naming a citation you
> emitted. Raise `ValueError` with a human-readable reason for bad input. Use
> `web/shared/charts.js` for charts; write no SVG yourself.
>
> Then write `tests/<MY-ID>/` covering a correct result, a negative input, and
> repeatability under a fixed seed, and run them with
> `python -m pytest tests/<MY-ID> -q`. Fix what fails and show me the real output —
> never describe a test as passing without running it.
>
> Finally write `docs/<MY-ID>/EXPLAIN.md`: the problem in plain English, the method
> you chose and what you rejected, your files and symbols, the data flow, your
> assumptions, your tests with actual measured outcomes, known limitations, one
> thing that failed and how you fixed it, and five questions you expect a judge to
> ask with your answers.

Replace `<MY-ID>` and the one-sentence description. Do not let it touch my files.

---

## 6. What to say to the judge

Twenty seconds each, about **your own** module:

1. What question does it answer for a conservation team?
2. What does it compute, and what did you deliberately not compute?
3. Show one number on screen and click its citation to prove where it came from.
4. Name one limitation honestly before the judge finds it.

Everything in your `EXPLAIN.md` should be something you can say without reading it.
