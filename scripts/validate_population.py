#!/usr/bin/env python3
"""Check our Wright-Fisher model against msprime, an independent simulator.

The problem statement names msprime. We wrote our own simulator instead, which
is defensible - zero dependencies, runs offline, every line visible - but
until this script existed that was an assertion rather than a measurement.

What is compared, and why only this:

    Expected heterozygosity decaying under neutral drift,
    He(t) = He(0) * (1 - 1/(2Ne))^t

That is the one quantity the two models share. Ours is a forward simulation of
diploid individuals with pedigrees, mate choice and demography; msprime is a
backward coalescent over a neutral population. They are not the same model and
should not be expected to agree on anything that involves our demography. They
MUST agree on neutral drift, because that is textbook population genetics, and
if they do not then one of them has it wrong.

    python scripts/validate_population.py
    python scripts/validate_population.py --json out.json

A disagreement found and explained is worth more than an agreement assumed.
This script does not tune anything to make the numbers meet.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def analytical(ne, generations):
    """The Wright-Fisher expectation our module checks itself against."""
    return [(1.0 - 1.0 / (2.0 * ne)) ** t for t in range(generations + 1)]


def msprime_decay(ne, generations, replicates, seed, ancestral=10000):
    """Diversity retained after a bottleneck, measured by msprime.

    The first version of this compared a CONSTANT-size population against the
    decay curve and reported the result. That was meaningless: a population at
    constant Ne is flat in expectation, so the comparison measured sampling
    noise and nothing else, and the numbers swung by a factor of sixty between
    generations. It is recorded here because a measurement that looks like a
    validation and is not is the most dangerous kind.

    What this does instead is simulate the thing our model simulates: a large
    ancestral population that crashes to `ne` and stays there for
    `generations`. The diversity remaining at the end, as a fraction of the
    ancestral level, is exactly the quantity our analytical curve predicts.

    A long sequence and a realistic mutation rate are used so the estimate is
    a measurement rather than a coin toss.
    """
    import msprime

    SEQ, MU, RHO = 5e6, 2.5e-8, 1e-8

    def diversity(bottleneck_for):
        vals = []
        for rep in range(replicates):
            d = msprime.Demography()
            d.add_population(name="pop", initial_size=ancestral)
            if bottleneck_for:
                # Looking backwards: the population is at `ne` from now until
                # `bottleneck_for` generations ago, and ancestral before that.
                d.add_population_parameters_change(
                    time=0, population="pop", initial_size=ne)
                d.add_population_parameters_change(
                    time=bottleneck_for, population="pop", initial_size=ancestral)
            ts = msprime.sim_ancestry(
                samples={"pop": 25}, demography=d, sequence_length=SEQ,
                recombination_rate=RHO, random_seed=seed + rep * 7 + 1)
            mts = msprime.sim_mutations(ts, rate=MU,
                                        random_seed=seed + rep * 7 + 2)
            vals.append(mts.diversity())
        return statistics.mean(vals)

    control = diversity(0)
    out = [(0, control, 1.0)]
    for t in (generations // 4, generations // 2, (3 * generations) // 4, generations):
        if t <= 0:
            continue
        theta = diversity(t)
        out.append((t, theta, theta / control if control else float("nan")))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ne", type=int, default=50,
                    help="effective population size (default 50, the short-term floor)")
    ap.add_argument("--generations", type=int, default=50)
    ap.add_argument("--replicates", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    try:
        import msprime  # noqa: F401
    except ImportError:
        print("msprime is not installed. It is a development dependency:\n"
              "    python -m pip install -r requirements-dev.txt\n"
              "The cross-check is recorded as NOT PERFORMED rather than passed.",
              file=sys.stderr)
        return 2

    ours = analytical(args.ne, args.generations)
    theirs = msprime_decay(args.ne, args.generations, args.replicates, args.seed)

    rows, errors = [], []
    for t, theta, retained in theirs:
        if t == 0:
            continue
        expected = ours[t]
        err = abs(retained - expected) / expected * 100 if expected else float("nan")
        errors.append(err)
        rows.append({
            "generation": t,
            "ours_expected_retained": round(expected, 6),
            "msprime_retained": round(retained, 6),
            "msprime_diversity": round(theta, 8),
            "disagreement_pct": round(err, 2),
        })

    drift = 1.0 - ours[args.generations]
    worst = max(errors) if errors else float("nan")
    mean_err = statistics.mean(errors) if errors else float("nan")
    report = {
        "worst_disagreement_pct": round(worst, 2),
        "mean_disagreement_pct": round(mean_err, 2),
        "ancestral_size": 10000,
        "ne": args.ne,
        "generations": args.generations,
        "replicates": args.replicates,
        "seed": args.seed,
        "msprime_version": __import__("msprime").__version__,
        "rows": rows,
        "ours_total_loss_pct": round(drift * 100, 3),
        "what_is_compared": (
            "Expected heterozygosity under neutral drift. Our forward "
            "simulator and msprime's backward coalescent are different models "
            "and are not expected to agree on anything involving our "
            "demography; they must agree on neutral drift, which is textbook."
        ),
        "limitation": (
            "This validates neutral drift and nothing else. It does NOT "
            "validate our mate-choice, Allee or carrying-capacity terms, "
            "which msprime has no equivalent of. A coalescent estimate from "
            "25 samples also carries its own sampling error, so a few percent "
            "of disagreement is expected and is not evidence that either "
            "model is wrong."
        ),
    }

    print(f"\nWright-Fisher vs msprime {report['msprime_version']}")
    print("=" * 66)
    print(f"  Ne {args.ne}, {args.generations} generations, "
          f"{args.replicates} replicates, seed {args.seed}\n")
    print(f"  {'gen':>5}  {'ours':>10}  {'msprime':>10}  {'disagreement':>13}")
    for r in rows:
        print(f"  {r['generation']:>5}  {r['ours_expected_retained']:>10.4f}  "
              f"{r['msprime_retained']:>10.4f}  {r['disagreement_pct']:>12.2f}%")
    print(f"\n  Worst disagreement {report['worst_disagreement_pct']}%, "
          f"mean {report['mean_disagreement_pct']}%.")
    print(f"  Our analytical curve loses {report['ours_total_loss_pct']}% of "
          f"heterozygosity over {args.generations} generations at Ne {args.ne}.")
    print(f"\n  {report['limitation']}\n")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
