"""
DREAMON benchmarks. Every number printed here is measured in this process.

  python scripts/benchmark.py
"""
import json
import random
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.bio import banded_nw, naive_nw, minimizer_anchors, parse_fasta  # noqa: E402
from features.crispr import feature as crispr  # noqa: E402
from features.genomics import feature as genomics  # noqa: E402
from features.population import feature as population  # noqa: E402


def rule(t):
    print(f"\n{'-' * 76}\n{t}\n{'-' * 76}")


def synth_pair(n, seed=7):
    rng = random.Random(seed)
    a = "".join(rng.choice("ACGT") for _ in range(n))
    b = list(a)
    for _ in range(max(1, n // 25)):          # ~4% divergence
        i = rng.randrange(n)
        b[i] = rng.choice([x for x in "ACGT" if x != b[i]])
    return a, "".join(b)


def bench_alignment():
    rule("1. ALIGNMENT  naive full-matrix vs k-mer-anchored banded Needleman-Wunsch")
    print(f"{'length':>8} {'naive ms':>10} {'banded ms':>11} {'speedup':>8} "
          f"{'naive KB':>10} {'banded KB':>10} {'identical':>10}")
    rows = []
    for n in (300, 600, 1200, 2400):
        a, b = synth_pair(n)
        diag, _, _ = minimizer_anchors(a, b, 12)

        tracemalloc.start()
        t = time.perf_counter()
        nres, nsc = naive_nw(a, b)
        nt = (time.perf_counter() - t) * 1000
        nmem = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()

        tracemalloc.start()
        t = time.perf_counter()
        bres, bsc = banded_nw(a, b, band=48, anchor_diag=diag)
        bt = (time.perf_counter() - t) * 1000
        bmem = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()

        same = (nres == bres) and (nsc == bsc)
        print(f"{n:>8} {nt:>10.1f} {bt:>11.1f} {nt / bt:>7.1f}x "
              f"{nmem:>10.0f} {bmem:>10.0f} {str(same):>10}")
        rows.append({"length": n, "naive_ms": round(nt, 1), "banded_ms": round(bt, 1),
                     "speedup": round(nt / bt, 2), "naive_kb": round(nmem),
                     "banded_kb": round(bmem), "identical": same})
    print("\n  Banded memory is O(n * band); naive is O(n * m). Alignments must be identical:")
    print(f"  identical on every size: {all(r['identical'] for r in rows)}")
    return rows


def bench_offtarget():
    rule("2. OFF-TARGET SCAN  k-mer seed index vs exhaustive (must be LOSSLESS)")
    out = {}
    for mode in ("exhaustive", "index"):
        t = time.perf_counter()
        r = crispr.run({"seed": 42, "scan_mode": mode, "max_mismatches": 4, "seed_blocks": 5})
        el = (time.perf_counter() - t) * 1000
        hits = {}
        for row in r["tables"][0]["rows"]:
            hits[row[0]] = (row[4], row[6])
        out[mode] = {"ms": el, "hits": hits,
                     "scan_ms": next(m["value"] for m in r["metrics"] if m["id"] == "CR-M9")}
        print(f"  {mode:>11}: total {el:8.1f} ms   scan {out[mode]['scan_ms']:8.1f} ms   "
              f"{len(hits)} guides")
    identical = out["index"]["hits"] == out["exhaustive"]["hits"]
    speedup = out["exhaustive"]["scan_ms"] / max(1e-9, out["index"]["scan_ms"])
    print(f"\n  identical hit sets: {identical}")
    print(f"  index speedup on the scan phase: {speedup:.2f}x")
    if not identical:
        for g in out["index"]["hits"]:
            if out["index"]["hits"][g] != out["exhaustive"]["hits"].get(g):
                print(f"    MISMATCH {g}: index={out['index']['hits'][g]} "
                      f"exhaustive={out['exhaustive']['hits'].get(g)}")
    return {"identical": identical, "speedup": round(speedup, 2),
            "index_scan_ms": out["index"]["scan_ms"],
            "exhaustive_scan_ms": out["exhaustive"]["scan_ms"]}


def audit_planted_offtargets():
    rule("3. PLANTED OFF-TARGET AUDIT  exact-coordinate recovery")
    truth = json.loads((ROOT / "data" / "crispr" / "planted_offtargets.json")
                       .read_text(encoding="utf-8"))
    r = crispr.run({"seed": 42, "max_mismatches": 4})
    rows = {row[0]: row for row in r["tables"][0]["rows"]}
    want = {}
    for s in truth["planted_sites"]:
        want.setdefault(s["guide"], []).append(s)
    proto = {d["name"]: d["protospacer"] for d in truth["decoy_guides"]}

    total = found = flagged = 0
    for name, sites in want.items():
        p = proto[name]
        res = crispr.run({"seed": 42, "guides": p, "max_mismatches": 4})
        got = {h[0]: h for h in res["tables"][1]["rows"]}
        hit = sum(1 for s in sites if s["position"] in got)
        total += len(sites)
        found += hit
        risk = rows.get(p, [None] * 7)[6]
        flagged += risk == "HIGH"
        print(f"  {name:<24} planted {len(sites):>2}  recovered {hit:>2}  risk={risk}")
    print(f"\n  exact-coordinate recovery: {found}/{total} "
          f"({found / total * 100:.0f}%)")
    print(f"  decoy guides flagged HIGH: {flagged}/{len(want)}")
    return {"recovered": found, "planted": total, "flagged": flagged, "decoys": len(want)}


def audit_planted_variants():
    rule("4. PLANTED VARIANT AUDIT  nonsynonymous vs neutral separation")
    truth = json.loads((ROOT / "data" / "genomics" / "ground_truth.json")
                       .read_text(encoding="utf-8"))
    r = genomics.run({"seed": 42})
    got = {row[1] for row in r["tables"][0]["rows"]}
    want = {d["nt_start"] for d in truth["nonsynonymous"]}
    rec = len(want & got)
    syn = next(m["value"] for m in r["metrics"] if m["id"] == "GN-M6")
    ident = next(m["value"] for m in r["metrics"] if m["id"] == "GN-M1")
    print(f"  planted nonsynonymous : {len(want)}")
    print(f"  recovered exactly     : {rec}  ({rec / len(want) * 100:.0f}%)")
    print(f"  planted synonymous    : {truth['meta']['counts']['synonymous']}")
    print(f"  reported synonymous   : {syn}")
    print(f"  identity              : {ident}%")
    return {"recovered": rec, "planted": len(want), "synonymous_reported": syn,
            "synonymous_planted": truth["meta"]["counts"]["synonymous"], "identity": ident}


def bench_rescue_margin():
    rule("5. GENETIC RESCUE MARGIN  optimal pairing vs random mating (12 founders)")
    print(f"{'seed':>10} {'A risk':>8} {'B risk':>8} {'C risk':>8} {'A He':>8} {'B He':>8} "
          f"{'C He':>8} {'B beats A':>10}")
    wins = 0
    rows = []
    for seed in (42, 20260101, 7, 1234, 99):
        r = population.run({"seed": seed, "replicates": 20, "generations": 50})
        d = {row[0][0]: row for row in r["tables"][0]["rows"]}
        aHe, bHe, cHe = d["A"][1], d["B"][1], d["C"][1]
        ok = isinstance(aHe, float) and isinstance(bHe, float) and bHe > aHe
        wins += ok
        print(f"{seed:>10} {d['A'][4]:>8} {d['B'][4]:>8} {d['C'][4]:>8} "
              f"{str(aHe):>8} {str(bHe):>8} {str(cHe):>8} {str(ok):>10}")
        rows.append({"seed": seed, "a_he": aHe, "b_he": bHe, "c_he": cHe,
                     "a_risk": d["A"][4], "b_risk": d["B"][4], "c_risk": d["C"][4],
                     "b_beats_a": ok})
    print(f"\n  optimal pairing beat random mating on He in {wins}/5 independent seeds")
    return {"wins": wins, "trials": 5, "rows": rows}


def main():
    print("=" * 76)
    print("DREAMON BENCHMARKS - every figure measured in this process, offline")
    print("=" * 76)
    out = {
        "alignment": bench_alignment(),
        "offtarget_scan": bench_offtarget(),
        "planted_offtarget_audit": audit_planted_offtargets(),
        "planted_variant_audit": audit_planted_variants(),
        "rescue_margin": bench_rescue_margin(),
    }
    p = ROOT / "benchmark_results.json"
    p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nwrote {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
