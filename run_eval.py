#!/usr/bin/env python
"""
DREAMON single-command CLI evaluator.

Reproduces every headline metric offline from cached data with zero network
calls and no API key.

    python run_eval.py                           # full coupled run, seed 42
    python run_eval.py --stage genomics          # one stage
    python run_eval.py --fasta-a a.fa --fasta-b b.fa --delta-temp 2.5 --seed 42
    python run_eval.py --guide GACCTGGTACCAGTTGCGAT
    python run_eval.py --species-bundle cached --json out.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.envelope import wrap, Timer  # noqa: E402

STAGES = ("genomics", "crispr", "habitat", "population", "pipeline")


def _read(p):
    if not p:
        return ""
    f = Path(p)
    if not f.exists():
        raise SystemExit(f"error: no such file: {p}")
    return f.read_text(encoding="utf-8")


def build_payload(args):
    pay = {
        "surrogate_fasta": _read(args.fasta_a),
        "target_fasta": _read(args.fasta_b),
        "genome_fasta": _read(args.genome),
        "delta_t": args.delta_temp,
        "warming_c": args.delta_temp,
        "generations": args.generations,
        "replicates": args.replicates,
        "founders": args.founders,
    }
    if args.guide:
        pay["guides"] = ",".join(args.guide)
    return pay


def main():
    ap = argparse.ArgumentParser(
        prog="run_eval.py", description="DREAMON offline reproducibility evaluator")
    ap.add_argument("--stage", choices=STAGES, default="pipeline",
                    help="which module to evaluate (default: pipeline, the coupled run)")
    ap.add_argument("--fasta-a", dest="fasta_a", help="surrogate (living relative) FASTA")
    ap.add_argument("--fasta-b", dest="fasta_b", help="target (endangered/extinct) FASTA")
    ap.add_argument("--genome", help="genome FASTA to scan for off-targets")
    ap.add_argument("--guide", action="append", default=[],
                    help="a 20 nt protospacer; repeatable")
    ap.add_argument("--species-bundle", default=None,
                    help="'cached' uses the bundled planted-truth fixtures")
    ap.add_argument("--delta-temp", type=float, default=2.5, help="climate shock in C")
    ap.add_argument("--seed", type=int, default=42, help="RNG seed")
    ap.add_argument("--generations", type=int, default=50)
    ap.add_argument("--replicates", type=int, default=20)
    ap.add_argument("--founders", type=int, default=12)
    ap.add_argument("--json", dest="json_out", help="write the full result envelope here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if args.species_bundle == "cached":
        args.fasta_a = args.fasta_a or "data/genomics/surrogate_locus.fasta"
        args.fasta_b = args.fasta_b or "data/genomics/target_locus.fasta"
        args.genome = args.genome or "data/crispr/surrogate_genome.fasta"

    if bool(args.fasta_a) != bool(args.fasta_b):
        raise SystemExit("error: pass both --fasta-a and --fasta-b, or neither")

    mod = __import__(f"features.{args.stage}.feature", fromlist=["run"])
    payload = build_payload(args)
    payload["seed"] = args.seed

    t_wall = time.perf_counter()
    try:
        with Timer() as t:
            body = mod.run(payload)
    except ValueError as e:
        raise SystemExit(f"INVALID INPUT: {e}")
    result = wrap(args.stage, args.seed, payload, body, t.ms)
    wall = time.perf_counter() - t_wall

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2), encoding="utf-8")

    if args.quiet:
        print(json.dumps({"run_id": result["run_id"],
                          "inputs_digest": result["inputs_digest"],
                          "gates": {g["id"]: g["state"] for g in result["gates"]}}))
        return 0

    w = 78
    print("=" * w)
    print(f"DREAMON evaluator  |  stage={args.stage}  seed={args.seed}  dT=+{args.delta_temp}C")
    print("=" * w)
    print(f"  {result['title']}")
    print(f"  {result['headline']}")
    print()
    print(f"  run_id        {result['run_id']}")
    print(f"  inputs_digest {result['inputs_digest']}")
    print(f"  engine        {result['engine']}   compute {result['duration_ms']} ms"
          f"   wall {wall * 1000:.0f} ms")
    print()
    print("  METRICS")
    for m in result["metrics"]:
        unit = f" {m['unit']}" if m.get("unit") else ""
        print(f"    {m['id']:<12} {m['label']:<42} {m['value']}{unit}")
    print()
    print("  SCIENTIFIC GATES")
    ok = True
    for g in result["gates"]:
        state = g["state"].upper()
        ok = ok and state == "MET"
        print(f"    [{state:^7}] {g['id']}")
        if g.get("evidence"):
            print(f"              evidence: {g['evidence'][:200]}")
    print()
    print(f"  citations {len(result['citations'])}   tables {len(result['tables'])}"
          f"   charts {len(result['charts'])}")
    print(f"  assumptions {len(result['assumptions'])}   limitations {len(result['limitations'])}")
    print("=" * w)
    print("  ALL GATES MET" if ok else "  SOME GATES NOT MET - see above")
    print("=" * w)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
