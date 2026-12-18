#!/usr/bin/env python3
"""Check our banded aligner against Biopython, an independent implementation.

The problem statement names Biopython and MAFFT. We wrote our own banded
Needleman-Wunsch instead, which is defensible - no dependency, runs offline,
and it is 10x faster and uses 23x less memory than the full matrix at 2,400
nucleotides - but we already prove that only against our OWN naive version.
Two implementations of the same idea agreeing proves less than one
implementation agreeing with somebody else's.

    python scripts/crosscheck_alignment.py
    python scripts/crosscheck_alignment.py --json out.json

A disagreement is expected and is not a failure. Aligners differ in how they
treat gaps at the ends of a sequence and in how they break ties between
equally-scoring paths, so two correct aligners can return different alignments
with the same score. What would be a failure is a difference in IDENTITY large
enough to change a conclusion, and that is what this measures.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.bio import banded_nw, parse_fasta  # noqa: E402

PAIRS = [
    ("panthera_tigris_TRPV3_cds.fasta", "panthera_leo_TRPV3_cds.fasta",
     "Amur tiger vs African lion (nuclear TRPV3)"),
    ("panthera_tigris_TRPV3_cds.fasta", "felis_catus_TRPV3_cds.fasta",
     "Amur tiger vs domestic cat (nuclear TRPV3)"),
    ("mammuthus_primigenius_MC1R_cds.fasta", "elephas_maximus_MC1R_cds.fasta",
     "Woolly mammoth vs Asian elephant (nuclear MC1R)"),
    ("sminthopsis_crassicaudata_CYTB_cds.fasta",
     "thylacinus_cynocephalus_CYTB_cds.fasta",
     "Fat-tailed dunnart vs thylacine (mitochondrial CYTB)"),
]


def identity(a, b):
    """Identity over aligned columns, counting only columns with two bases.

    Gap columns are excluded from the denominator on both sides, so the two
    implementations are measured the same way and a difference in gap handling
    cannot masquerade as a difference in identity.
    """
    m = n = 0
    for x, y in zip(a, b):
        if x == "-" or y == "-":
            continue
        n += 1
        if x == y:
            m += 1
    return (round(m / n * 100, 3) if n else 0.0), m, n


def ours(s, t):
    t0 = time.perf_counter()
    (a, b), score = banded_nw(s, t, band=max(64, abs(len(s) - len(t)) + 64))
    ms = (time.perf_counter() - t0) * 1000
    ident, m, n = identity(a, b)
    return {"identity": ident, "matches": m, "columns": n,
            "score": score, "ms": round(ms, 1)}


def biopython(s, t):
    from Bio import Align

    al = Align.PairwiseAligner()
    al.mode = "global"
    # Deliberately matched to our own scoring so the comparison is of the
    # ALGORITHM and not of two different scoring schemes.
    al.match_score, al.mismatch_score = 2, -3
    al.open_gap_score, al.extend_gap_score = -5, -5

    t0 = time.perf_counter()
    best = al.align(s, t)[0]
    ms = (time.perf_counter() - t0) * 1000
    lines = str(best).split("\n")
    # Biopython's printed alignment interleaves the two rows with a match line.
    rows = [l for i, l in enumerate(lines) if l and not l.startswith(" ")]
    a = "".join(l.split()[-1] for l in lines if l.startswith("target"))
    b = "".join(l.split()[-1] for l in lines if l.startswith("query"))
    if not a or not b:                      # older formatting
        a, b = rows[0], rows[2] if len(rows) > 2 else rows[-1]
    ident, m, n = identity(a, b)
    return {"identity": ident, "matches": m, "columns": n,
            "score": float(best.score), "ms": round(ms, 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    try:
        import Bio  # noqa: F401
    except ImportError:
        print("biopython is not installed. It is a development dependency:\n"
              "    python -m pip install -r requirements-dev.txt\n"
              "The cross-check is recorded as NOT PERFORMED rather than passed.",
              file=sys.stderr)
        return 2

    G = ROOT / "real_data" / "genomics"
    rows = []
    for fa, fb, label in PAIRS:
        pa, pb = G / fa, G / fb
        if not (pa.is_file() and pb.is_file()):
            rows.append({"pair": label, "status": "skipped - file not in this checkout"})
            continue
        s = parse_fasta(pa.read_text(encoding="utf-8"))[0][1]
        t = parse_fasta(pb.read_text(encoding="utf-8"))[0][1]
        o, b = ours(s, t), biopython(s, t)
        rows.append({
            "pair": label, "length": f"{len(s)} vs {len(t)} nt",
            "ours_identity": o["identity"], "biopython_identity": b["identity"],
            "difference_pct_points": round(abs(o["identity"] - b["identity"]), 3),
            "ours_ms": o["ms"], "biopython_ms": b["ms"],
            "speedup": (round(b["ms"] / o["ms"], 1) if o["ms"] else "unknown"),
            "status": "compared",
        })

    done = [r for r in rows if r.get("status") == "compared"]
    worst = max((r["difference_pct_points"] for r in done), default=float("nan"))

    report = {
        "biopython_version": __import__("Bio").__version__,
        "scoring": "match +2, mismatch -3, gap -5, matched on both sides",
        "rows": rows,
        "worst_difference_pct_points": worst,
        "what_a_difference_means": (
            "Aligners differ in how they treat gaps at the ends of a sequence "
            "and in how they break ties between equally-scoring paths, so two "
            "correct implementations can return different alignments with the "
            "same score. A difference of a few hundredths of a percentage "
            "point in identity is that, not an error. A difference large "
            "enough to change a conclusion would be."
        ),
    }

    print(f"\nBanded Needleman-Wunsch vs Biopython {report['biopython_version']}")
    print("=" * 78)
    print(f"  {'pair':<46} {'ours':>8} {'biopython':>10} {'diff':>7}")
    for r in rows:
        if r.get("status") != "compared":
            print(f"  {r['pair']:<46} {r['status']}")
            continue
        print(f"  {r['pair']:<46} {r['ours_identity']:>7.3f}% "
              f"{r['biopython_identity']:>9.3f}% {r['difference_pct_points']:>6.3f}")
    print(f"\n  Worst difference in identity: {worst} percentage points.")
    print(f"\n  {report['what_a_difference_means']}\n")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
