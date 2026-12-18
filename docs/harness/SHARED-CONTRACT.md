# Shared contract — read once, then work only in your own harness

Both backend members must honour this. It is short on purpose. Everything else
is in your own harness file, and **you do not need to read the other person's.**

Written 18 December 2026, 16:00 IST. Mentoring round: **17:00**.

---

## 1. Who owns what — do not cross these lines

| Owner | Files you may edit | Files you must NOT touch |
|---|---|---|
| **Member 1 — Ancient DNA & Genomics** | `features/genomics/`, `features/constraint/` (new), `data/ancient/` (new), `real_data/genomics/`, `tests/test_genomics*.py`, `tests/test_constraint.py`, `docs/harness/MEMBER-1-*.md` | anything under `features/habitat/`, `features/population/`, `features/trophic/`, `web/` |
| **Member 2 — Rewilding Twin** | `features/habitat/`, `features/trophic/` (new), `data/iucn/` (new), `data/worldclim/` (new), `real_data/habitat/`, `tests/test_habitat*.py`, `tests/test_trophic.py`, `docs/harness/MEMBER-2-*.md` | anything under `features/genomics/`, `features/crispr/`, `features/constraint/`, `web/` |
| **Member 3 — Validation & Stage** | `scripts/`, `run_eval.py`, `EVAL_REPORT.md`, new files under `tests/` | `features/` (any), `web/` |
| **Atharv — UI/UX** | `web/` | `features/`, `shared/` |

**Nobody edits** `shared/envelope.py`, `server.py`, `mcp_server.py` without saying so
in the group first. Those three are the spine; a change there breaks everyone.

If you genuinely need something in someone else's file, **ask them to add it** rather
than editing it. One hour is not enough time to resolve a merge conflict.

## 2. Branch and commit

```bash
git checkout -b feat/ancient-genomics      # Member 1
git checkout -b feat/rewilding-twin        # Member 2
```

Commit in **natural language**, describing what changed and why — not `fix stuff`.
Push early and often; do not sit on an hour of uncommitted work.

**A pre-commit hook rejects any commit that names an AI vendor or assistant in the
staged diff.** This is deliberate: the repository is Atharv's work and is presented
as such. If your commit is blocked for this reason, reword the line - do not bypass
the hook with `--no-verify`.

## 3. The result contract — this is non-negotiable

Your module is a single function:

```python
def run(payload: dict) -> dict:
```

It returns a plain dict with these keys. The server wraps it; you never build the
envelope yourself.

```python
return {
    "title":   "Human-readable module name",
    "headline": "One sentence stating what was found, with the key number in it.",
    "metrics": [
        {"id": "XX-M1", "label": "Plain English label", "value": 0.0,
         "unit": "%", "kind": "ratio", "note": "optional context",
         "cites": ["XX-S1"]},
    ],
    "tables":  [{"id": "XX-T1", "title": "...", "columns": [...], "rows": [[...]]}],
    "charts":  [{"id": "XX-C1", "kind": "line|bar|grid", ...}],
    "citations": [
        {"id": "XX-S1", "kind": "input|computation|assumption|index|record",
         "label": "...", "value": "...", "note": "..."},
    ],
    "assumptions": ["..."],
    "limitations": ["..."],
    "gates": [{"id": "<a known gate id>", "state": "met|partial|open",
               "reason": "...", "evidence": "the measurement that proves it"}],
    "handoff": {...},   # optional: what the next stage needs
}
```

### Five rules the code enforces — you will hit these

1. **A result with no citations is refused.** The server returns `uncited_result`.
   Every module must cite at least one thing.
2. **A gate may only say `"met"` if `evidence` is a non-empty string** naming the
   measurement that proves it. `validate_gates()` raises otherwise.
3. **Unknown is never zero.** If you cannot measure something, the value is the
   string `"unknown"`. Never `0`, never `-1`, never `None` silently.
4. **Wall-clock timings must be marked `"volatile": True`.** Anything not marked
   volatile must be identical across two runs with the same seed, or
   `test_determinism_same_seed_same_result` fails.
5. **Same seed + same inputs = same result.** No unseeded `random`, no
   `datetime.now()` inside a calculation. Use `numpy.random.default_rng(seed)`.

Known gate ids (use one of these, or agree a new one in the group):
`molecular-comparison`, `crispr-off-target-audit`, `population-genetic-rescue`,
`climate-shock-coupling`.

## 4. How to run and check your work

```bash
python server.py                       # dashboard on http://127.0.0.1:8765
python -m pytest -q tests/             # the whole suite must stay green
python -m pytest -q tests/test_genomics.py   # just yours, while iterating
```

**Before you push:** run the full suite. 181 tests pass right now. If your change
drops that number, fix it before pushing — a red suite in the last hour costs
everyone.

## 5. Real data, and the one thing you must never do

If you add a real dataset, you must also add its **provenance**: the accession or
URL, the coordinates or query, and a check that proves the file is what you say it
is. See `real_data/inputdata.md` for the pattern.

**Never label synthetic data as real.** If you cannot fetch something, ship it as
clearly-labelled synthetic with planted truth and say so in `limitations`. A
fabricated accession number is the one mistake that ends the project — and a judge
who finds one stops believing everything else.

Synthetic data with planted truth is **not** a weakness. It is how we prove accuracy
(12/12 variants, 11/11 off-targets recovered). Real data proves it works on the
world; synthetic data proves it is correct. Say it in that order.
