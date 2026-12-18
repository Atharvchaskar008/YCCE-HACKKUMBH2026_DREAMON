#!/usr/bin/env python3
"""Rehearse the live stage test, on input we did not choose.

The problem statement carries a pass/fail live test: a judge uploads an unseen
ortholog FASTA pair and a +2.5 C warming shock, and watches us verify coding-diff
extraction, collision-free gRNA ranking, and updated habitat boundaries.

Every demonstration before this one used data we picked ourselves, which exercises
the happy path and nothing else. This script does what the judge will do, end to
end, and prints PASS or FAIL for each required behaviour. It exits non-zero if any
check fails, so it can be wired into CI.

    python scripts/stage_rehearsal.py --fasta-a A.fasta --fasta-b B.fasta
    python scripts/stage_rehearsal.py --hostile        # try to break it on purpose
    python scripts/stage_rehearsal.py --markdown       # table for EVAL_REPORT.md

The hostile pass matters as much as the happy one. A judge can drag any file onto
the page. A clear refusal is a pass; a Python traceback on the projector is a fail,
and is the worst outcome available to us.
"""
from __future__ import annotations

import argparse
import io
import json
import random
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.envelope import Timer, wrap  # noqa: E402

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"


class Check:
    __slots__ = ("stage", "name", "state", "detail", "ms")

    def __init__(self, stage, name, state, detail="", ms=0):
        self.stage, self.name, self.state = stage, name, state
        self.detail, self.ms = detail, ms


def run_stage(stage: str, payload: dict, seed: int):
    """Drive a module exactly as run_eval.py and the server do."""
    mod = __import__(f"features.{stage}.feature", fromlist=["run"])
    pay = dict(payload)
    pay["seed"] = seed
    with Timer() as t:
        body = mod.run(pay)
    return wrap(stage, seed, pay, body, t.ms)


def metric(result, mid, default=None):
    for m in result.get("metrics") or []:
        if m.get("id") == mid:
            return m.get("value")
    return default


def metric_by_label(result, needle, default=None):
    needle = needle.lower()
    for m in result.get("metrics") or []:
        if needle in str(m.get("label", "")).lower():
            return m.get("value")
    return default


# --------------------------------------------------------------------------
# The judge's sequence
# --------------------------------------------------------------------------

def rehearse(fasta_a: str, fasta_b: str, genome: str, delta_t: float,
             seed: int, generations: int, replicates: int) -> list[Check]:
    checks: list[Check] = []

    def guard(stage, name, fn):
        t0 = time.perf_counter()
        try:
            fn()
            checks.append(Check(stage, name, PASS, ms=int((time.perf_counter() - t0) * 1000)))
        except AssertionError as e:
            checks.append(Check(stage, name, FAIL, str(e),
                                int((time.perf_counter() - t0) * 1000)))
        except Exception as e:
            checks.append(Check(stage, name, FAIL,
                                f"{type(e).__name__}: {e}",
                                int((time.perf_counter() - t0) * 1000)))

    state = {}

    # ---- 1. coding-diff extraction on the unseen pair
    def genomics():
        r = run_stage("genomics", {"surrogate_fasta": fasta_a,
                                   "target_fasta": fasta_b}, seed)
        state["genomics"] = r
        ident = metric(r, "GN-M1")
        nonsyn = metric(r, "GN-M5")
        syn = metric(r, "GN-M6")
        assert isinstance(ident, (int, float)), f"identity is not a number: {ident!r}"
        assert 0.0 <= ident <= 100.0, f"identity {ident} is outside 0-100"
        assert isinstance(nonsyn, int), "nonsynonymous count missing"
        assert isinstance(syn, int), "synonymous count missing"
        assert r.get("citations"), "result carries no citations"
        state["diff"] = f"identity {ident}%, {nonsyn} nonsyn / {syn} syn"

    guard("genomics", "Coding-diff extracted from an unseen ortholog pair", genomics)

    # ---- 2. collision-free gRNA ranking
    def crispr():
        r = run_stage("crispr", {"genome_fasta": genome}, seed)
        state["crispr"] = r
        sites = metric(r, "CR-M1")
        chosen = metric(r, "CR-M4")
        assert isinstance(sites, int) and sites > 0, f"no PAM sites discovered ({sites!r})"
        assert isinstance(chosen, int), "no multiplex set size reported"
        # Tables in this project carry a "label", not a "title"; match on all
        # three keys so a rename of either does not silently skip the check.
        def _text(t):
            return " ".join(str(t.get(k, "")) for k in ("id", "label", "title")).lower()
        tbl = next((t for t in r.get("tables") or []
                    if "multiplex" in _text(t) or "selected" in _text(t)), None)
        assert tbl is not None, "no table of the chosen guide set"
        guides = [row[0] for row in tbl.get("rows") or [] if row and isinstance(row[0], str)]
        assert len(guides) == len(set(guides)), "the chosen set repeats a guide"
        state["guides"] = f"{sites} PAM sites, set of {chosen}"

    guard("crispr", "PAM discovery and a collision-free guide set", crispr)

    # ---- 3. the off-target audit must report exact coordinates
    def coords():
        r = state.get("crispr")
        assert r is not None, "the CRISPR stage did not run"
        hits = next((t for t in r.get("tables") or []
                     if "mismatch offsets" in " ".join(
                         str(c).lower() for c in t.get("columns") or [])), None)
        assert hits is None or hits.get("rows") is not None, "off-target table has no rows key"
        assert hits is not None, "no off-target table carrying mismatch offsets"
        cols = [str(c).lower() for c in hits["columns"]]
        for needed in ("position", "strand", "mismatch"):
            assert any(needed in c for c in cols), f"off-target table has no {needed} column"
        state["coords"] = f"{len(hits.get('rows') or [])} hits with exact coordinates"

    guard("crispr", "Off-target hits carry exact coordinates and mismatch offsets", coords)

    # ---- 4. habitat boundaries must actually move under the shock
    def habitat():
        r = run_stage("habitat", {"delta_t": delta_t, "warming_c": delta_t}, seed)
        state["habitat"] = r
        base = metric_by_label(r, "baseline")
        warm = metric_by_label(r, "+")
        if not isinstance(base, (int, float)):
            base = metric(r, "HA-M1")
        assert isinstance(base, (int, float)), "no baseline habitat area reported"
        changed = any(
            isinstance(m.get("value"), (int, float)) and m["value"] != 0
            for m in r.get("metrics") or []
            if "change" in str(m.get("label", "")).lower()
        )
        assert changed, f"a {delta_t} C shock moved no habitat boundary at all"
        state["habitat_note"] = r.get("headline", "")[:90]

    guard("habitat", f"Habitat boundaries move under a +{delta_t} C shock", habitat)

    # ---- 5. the mandatory benchmark: rescue must beat random mating on BOTH
    def population():
        r = run_stage("population", {"generations": generations,
                                     "replicates": replicates}, seed)
        state["population"] = r
        txt = json.dumps(r)
        assert "heterozygosity" in txt.lower() or "He" in txt, \
            "no heterozygosity reported"
        gate = next((g for g in r.get("gates") or []
                     if g.get("id") == "population-genetic-rescue"), None)
        assert gate is not None, "the genetic-rescue gate is missing"
        assert gate.get("state") == "met", \
            f"rescue gate is {gate.get('state')!r}: {gate.get('reason', '')[:120]}"
        assert str(gate.get("evidence", "")).strip(), \
            "the gate claims met with no evidence"
        state["rescue"] = gate["evidence"][:110]

    guard("population", f"Rescue beats random mating over {generations} generations",
          population)

    # ---- 6. reproducibility: the judge may ask us to run it twice
    def determinism():
        a = state.get("genomics")
        assert a is not None, "the genomics stage did not run"
        b = run_stage("genomics", {"surrogate_fasta": fasta_a,
                                   "target_fasta": fasta_b}, seed)
        assert a["inputs_digest"] == b["inputs_digest"], "inputs digest differs between runs"
        sci_a = [(m["id"], m["value"]) for m in a["metrics"] if not m.get("volatile")]
        sci_b = [(m["id"], m["value"]) for m in b["metrics"] if not m.get("volatile")]
        assert sci_a == sci_b, "the same seed produced different science"
        state["determinism"] = a["inputs_digest"][:26] + "..."

    guard("all", "Same inputs and seed reproduce the same result", determinism)

    return checks


# --------------------------------------------------------------------------
# Hostile inputs — a judge can drag any file onto the page
# --------------------------------------------------------------------------

PROTEIN = ">sp|P69905|HBA_HUMAN\nMVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHFDLSHGSAQVKGHG\n"
AMBIG   = ">ambiguous\n" + ("ACGTNNNNNRYWSMKBDHVACGT" * 12) + "\n"
SHORT   = ">tiny\nACGT\n"
EMPTY   = ""
HEADER  = ">header with no sequence at all\n"
NOHEAD  = "ACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGTACGT\n"
# Long enough to clear the 60 nt minimum, so this fixture actually tests the
# formatting it is named for rather than tripping the length check first.
_BODY   = "acgtacgtacgtacgtacgt"
CRLF    = (">windows line endings, lowercase, blank lines\r\n"
           + _BODY + "\r\n\r\n" + _BODY.upper() + "\r\n\r\n" + _BODY + "\r\n")
CRLF_B  = (">windows b\r\n" + _BODY + "\r\n\r\n" + _BODY.upper() + "\r\n\r\n"
           + "acgtacgtacgtacgtacgA" + "\r\n")
NSEQ    = ">with N runs\n" + ("ACGTNNNNNNACGTACGTAC" * 4) + "\n"
NSEQ_B  = ">with N runs b\n" + ("ACGTNNNNNNACGTACGTAG" * 4) + "\n"


def _long_seq(n, seed=11):
    rng = random.Random(seed)
    return ">oversized\n" + "".join(rng.choice("ACGT") for _ in range(n)) + "\n"


# Each entry must test the thing it is named for. Three of these originally
# tripped the 60 nt minimum first, so they all reported the same refusal and
# only looked like coverage - the formatting fixtures are now long enough to
# reach the code they are meant to exercise.
HOSTILE = [
    ("Protein FASTA where DNA was expected", {"surrogate_fasta": PROTEIN, "target_fasta": PROTEIN}),
    ("Rare IUPAC ambiguity codes",            {"surrogate_fasta": AMBIG, "target_fasta": AMBIG}),
    ("N runs (unread stretches)",             {"surrogate_fasta": NSEQ, "target_fasta": NSEQ_B}),
    ("Sequence far below the minimum length", {"surrogate_fasta": SHORT, "target_fasta": SHORT}),
    ("Empty file",                            {"surrogate_fasta": EMPTY, "target_fasta": HEADER}),
    ("Header with no sequence",               {"surrogate_fasta": HEADER, "target_fasta": HEADER}),
    ("No FASTA header at all",                {"surrogate_fasta": NOHEAD, "target_fasta": NOHEAD}),
    ("Lowercase bases, CRLF, blank lines",    {"surrogate_fasta": CRLF, "target_fasta": CRLF_B}),
    ("Wildly mismatched lengths",             {"surrogate_fasta": CRLF, "target_fasta": _long_seq(9000)}),
    ("Oversized sequence past the cap",       {"surrogate_fasta": _long_seq(400_000),
                                               "target_fasta": _long_seq(400_000, 12)}),
    ("Only one of the two sequences given",   {"surrogate_fasta": CRLF}),
]


def hostile_pass(seed: int) -> list[Check]:
    """A readable refusal is a PASS. An unhandled exception is a FAIL."""
    out = []
    for name, payload in HOSTILE:
        t0 = time.perf_counter()
        ms = lambda: int((time.perf_counter() - t0) * 1000)  # noqa: E731
        try:
            r = run_stage("genomics", payload, seed)
            ident = metric(r, "GN-M1")
            out.append(Check("hostile", name, PASS,
                             f"handled and ran; identity {ident}", ms()))
        except ValueError as e:
            # The module's own validation. This is the designed path.
            msg = str(e)
            readable = len(msg) > 12 and not msg.startswith(("Traceback", "<"))
            out.append(Check("hostile", name, PASS if readable else FAIL,
                             f"refused: {msg[:120]}", ms()))
        except RecursionError as e:
            out.append(Check("hostile", name, FAIL,
                             f"RecursionError (would crash the page): {e}", ms()))
        except MemoryError:
            out.append(Check("hostile", name, FAIL, "MemoryError", ms()))
        except Exception as e:
            out.append(Check("hostile", name, FAIL,
                             f"UNHANDLED {type(e).__name__}: {str(e)[:120]}", ms()))
    return out


# --------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------

def render(checks, markdown=False) -> str:
    buf = io.StringIO()
    if markdown:
        buf.write("| Stage | Check | Result | Detail | ms |\n")
        buf.write("|---|---|---|---|---:|\n")
        for c in checks:
            mark = {"PASS": "PASS", "FAIL": "**FAIL**", "SKIP": "skip"}[c.state]
            detail = c.detail.replace("|", "\\|")[:150]
            buf.write(f"| {c.stage} | {c.name} | {mark} | {detail} | {c.ms} |\n")
        return buf.getvalue()

    width = max((len(c.name) for c in checks), default=20) + 2
    for c in checks:
        buf.write(f"  [{c.state}] {c.name.ljust(width)} {c.ms:>6} ms")
        if c.detail:
            buf.write(f"\n         {c.detail[:150]}")
        buf.write("\n")
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser(
        description="Rehearse the live stage test on input we did not choose.")
    ap.add_argument("--fasta-a", help="surrogate / living relative FASTA")
    ap.add_argument("--fasta-b", help="target / endangered or extinct FASTA")
    ap.add_argument("--genome", help="locus FASTA to scan for off-targets")
    ap.add_argument("--delta-temp", type=float, default=2.5)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--generations", type=int, default=50)
    ap.add_argument("--replicates", type=int, default=8,
                    help="lower than the default 20 so a rehearsal stays quick")
    ap.add_argument("--hostile", action="store_true",
                    help="run only the hostile-input pass")
    ap.add_argument("--all", action="store_true",
                    help="run the judge's sequence AND the hostile pass")
    ap.add_argument("--markdown", action="store_true",
                    help="emit a markdown table for EVAL_REPORT.md")
    args = ap.parse_args()

    read = lambda p: Path(p).read_text(encoding="utf-8") if p else ""  # noqa: E731
    for p in (args.fasta_a, args.fasta_b, args.genome):
        if p and not Path(p).exists():
            raise SystemExit(f"error: no such file: {p}")

    checks = []
    t0 = time.perf_counter()

    if not args.hostile:
        checks += rehearse(read(args.fasta_a), read(args.fasta_b), read(args.genome),
                           args.delta_temp, args.seed, args.generations, args.replicates)
    if args.hostile or args.all:
        checks += hostile_pass(args.seed)

    wall = time.perf_counter() - t0
    failed = [c for c in checks if c.state == FAIL]

    if args.markdown:
        print(render(checks, markdown=True))
        print(f"\n{len(checks) - len(failed)} of {len(checks)} checks passed "
              f"in {wall:.1f} s.\n")
    else:
        print("\nDREAMON - live stage rehearsal")
        print("=" * 68)
        print(render(checks))
        print("=" * 68)
        print(f"  {len(checks) - len(failed)} of {len(checks)} passed in {wall:.1f} s")
        if failed:
            print("\n  FAILED:")
            for c in failed:
                print(f"    - {c.name}: {c.detail[:160]}")
        print()

    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:
        traceback.print_exc()
        sys.exit(2)
