#!/usr/bin/env python
"""
DREAMON live stage rehearsal runner (Task A).

Runs the four scientific stages end-to-end on an arbitrary ortholog FASTA pair
and warming shock (+2.5 C by default), verifies every stage's pass/fail
contract, prints a stage-by-stage PASS/FAIL table with wall-clock timings, and
exits non-zero on any failure or invalid input (never printing a traceback).

Usage:
    python scripts/stage_rehearsal.py --fasta-a A.fa --fasta-b B.fa --delta-temp 2.5
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run_eval  # noqa: E402
from features.crispr import feature as crispr_mod  # noqa: E402
from features.genomics import feature as genomics_mod  # noqa: E402
from features.habitat import feature as habitat_mod  # noqa: E402
from features.population import feature as population_mod  # noqa: E402


def _read_text_safe(path_str: str, label: str) -> str:
    """Read a FASTA file cleanly, raising ValueError with a readable reason on error."""
    p = Path(path_str)
    if not p.exists():
        raise ValueError(f"{label} file not found: {path_str}")
    if p.is_dir():
        raise ValueError(f"{label} path is a directory, expected a FASTA file: {path_str}")
    try:
        text = p.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label} file is not valid UTF-8 text ({p.name}): {exc.reason}")
    except OSError as exc:
        raise ValueError(f"could not read {label} file ({p.name}): {exc.strerror or exc}")
    if not text.strip():
        raise ValueError(f"{label} file is empty: {path_str}")
    return text


def _metric_map(result: dict) -> dict:
    return {m["id"]: m["value"] for m in result.get("metrics", [])}


def _sequence_length_from_fasta(text: str) -> int:
    return sum(len(ln.strip()) for ln in text.splitlines() if ln.strip() and not ln.strip().startswith(">"))


def run_rehearsal(
    fasta_a_path: str,
    fasta_b_path: str,
    delta_temp: float = 2.5,
    genome_path: str | None = None,
    seed: int = 42,
    generations: int = 50,
    replicates: int = 20,
    founders: int = 12,
    max_stage_nt: int = 25_000,
) -> tuple[bool, list[dict], float]:
    """Execute all four stages and return (all_passed, stage_rows, total_ms)."""
    surrogate_fasta = _read_text_safe(fasta_a_path, "--fasta-a")
    target_fasta = _read_text_safe(fasta_b_path, "--fasta-b")
    genome_fasta = _read_text_safe(genome_path, "--genome") if genome_path else surrogate_fasta

    for label, txt in (("--fasta-a", surrogate_fasta), ("--fasta-b", target_fasta)):
        nt_len = _sequence_length_from_fasta(txt)
        if nt_len > max_stage_nt:
            raise ValueError(
                f"{label} is {nt_len:,} nt; live stage rehearsal caps locus length at "
                f"{max_stage_nt:,} nt to keep stage runtime interactive (pass --max-stage-nt to override)."
            )

    base_args = argparse.Namespace(
        fasta_a=None,
        fasta_b=None,
        genome=None,
        guide=[],
        delta_temp=delta_temp,
        seed=seed,
        generations=generations,
        replicates=replicates,
        founders=founders,
    )
    # Reuse run_eval.build_payload structure
    payload_template = run_eval.build_payload(base_args)
    payload_template["surrogate_fasta"] = surrogate_fasta
    payload_template["target_fasta"] = target_fasta
    payload_template["genome_fasta"] = genome_fasta
    payload_template["seed"] = seed

    rows: list[dict] = []
    t_all = time.perf_counter()

    # ------------------------------------------------- Stage 1: Genomics
    t0 = time.perf_counter()
    g_res = genomics_mod.run({
        "seed": seed,
        "surrogate_fasta": surrogate_fasta,
        "target_fasta": target_fasta,
    })
    g_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    gm = _metric_map(g_res)
    ident = gm.get("GN-M1")
    nonsyn = gm.get("GN-M5")
    syn = gm.get("GN-M6")
    g_ok = (
        isinstance(ident, (int, float)) and 0.0 < float(ident) <= 100.0
        and isinstance(nonsyn, int) and nonsyn >= 0
        and isinstance(syn, int) and syn >= 0
    )
    rows.append({
        "stage": "1. genomics",
        "status": "PASS" if g_ok else "FAIL",
        "ms": g_ms,
        "detail": f"identity={ident}%, nonsyn={nonsyn}, syn={syn}",
    })

    # ------------------------------------------------- Stage 2: CRISPR
    t0 = time.perf_counter()
    c_res = crispr_mod.run({
        "seed": seed,
        "genome_fasta": genome_fasta,
    })
    c_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    cm = _metric_map(c_res)
    ch = c_res.get("handoff") or {}
    pam_sites = cm.get("CR-M1", 0)
    guides_eval = cm.get("CR-M2", 0)
    mset = ch.get("multiplex_set") or []
    high_risk = set(ch.get("high_risk_guides") or [])
    collision_free = (
        len(mset) > 0
        and len(mset) == len(set(mset))
        and not (set(mset) & high_risk)
    )
    c_ok = (
        isinstance(pam_sites, int) and pam_sites > 0
        and isinstance(guides_eval, int) and guides_eval > 0
        and collision_free
    )
    rows.append({
        "stage": "2. crispr",
        "status": "PASS" if c_ok else "FAIL",
        "ms": c_ms,
        "detail": (
            f"PAM_sites={pam_sites}, ranked={guides_eval}, "
            f"multiplex={len(mset)} (collision_free={collision_free})"
        ),
    })

    # ------------------------------------------------- Stage 3: Habitat
    t0 = time.perf_counter()
    h_res = habitat_mod.run({
        "seed": seed,
        "warming_c": float(delta_temp),
    })
    h_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    hm = _metric_map(h_res)
    hh = h_res.get("handoff") or {}
    delta_area = hm.get("HA-M3", 0)
    lost_cells = hm.get("HA-M4", 0)
    k_base = hh.get("k_baseline")
    k_warm = hh.get("k_warmed")
    boundaries_moved = (
        (isinstance(delta_area, (int, float)) and delta_area != 0)
        or (isinstance(lost_cells, int) and lost_cells > 0)
        or (k_base is not None and k_warm is not None and k_warm != k_base)
    )
    rows.append({
        "stage": "3. habitat",
        "status": "PASS" if boundaries_moved else "FAIL",
        "ms": h_ms,
        "detail": f"dArea={delta_area} km2, lost_cells={lost_cells}, K={k_base}->{k_warm}",
    })

    # ------------------------------------------------- Stage 4: Population
    t0 = time.perf_counter()
    load = int((g_res.get("handoff") or {}).get("deleterious_load", 0))
    loci_needed = max(20, load)
    eff = ch.get("rescue_efficiency", 0.9)
    pen = ch.get("offtarget_fitness_penalty", 0.0)
    p_res = population_mod.run({
        "seed": seed,
        "generations": generations,
        "replicates": replicates,
        "founders": founders,
        "loci": loci_needed,
        "deleterious_load": load,
        "rescue_efficiency": eff if eff != "unknown" else 0.9,
        "offtarget_penalty": pen if pen != "unknown" else 0.0,
        "carrying_capacity": max(4, min(int(k_base), 400)),
        "k_warmed": max(4, min(int(k_warm), 400)),
        "thermal_stress": float(hh.get("thermal_stress", 0.0)),
    })
    p_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    ph = p_res.get("handoff") or {}
    he_arms = ph.get("he_by_arm") or {}
    risk_arms = ph.get("risk_by_arm") or {}
    he_a, he_c = he_arms.get("A"), he_arms.get("C")
    rk_a, rk_c = risk_arms.get("A"), risk_arms.get("C")
    he_beats = isinstance(he_c, (int, float)) and (
        (isinstance(he_a, (int, float)) and he_c > he_a)
        or (he_a == "unknown" and isinstance(rk_a, (int, float)) and rk_a == 1.0)
    )
    risk_beats = isinstance(rk_a, (int, float)) and isinstance(rk_c, (int, float)) and rk_c < rk_a
    p_ok = he_beats and risk_beats
    rows.append({
        "stage": "4. population",
        "status": "PASS" if p_ok else "FAIL",
        "ms": p_ms,
        "detail": f"He A={he_a} -> C={he_c}; ext_risk A={rk_a} -> C={rk_c}",
    })

    total_ms = round((time.perf_counter() - t_all) * 1000.0, 1)
    all_passed = all(r["status"] == "PASS" for r in rows)
    return all_passed, rows, total_ms


def _print_table(rows: list[dict], total_ms: float, delta_temp: float, seed: int) -> None:
    w = 88
    print("=" * w)
    print(f"DREAMON STAGE REHEARSAL  |  delta_temp=+{delta_temp} C  seed={seed}")
    print("=" * w)
    print(f"{'STAGE':<16} {'STATUS':<8} {'TIME (ms)':>10}   {'MEASURED OUTCOME'}")
    print("-" * w)
    for r in rows:
        print(f"{r['stage']:<16} {r['status']:<8} {r['ms']:>10.1f}   {r['detail']}")
    print("-" * w)
    verdict = "PASS" if all(r["status"] == "PASS" for r in rows) else "FAIL"
    print(f"{'OVERALL':<16} {verdict:<8} {total_ms:>10.1f}   end-to-end wall time")
    print("=" * w)


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="stage_rehearsal.py",
        description="End-to-end DREAMON live stage rehearsal on an arbitrary ortholog pair",
    )
    ap.add_argument("--fasta-a", required=True, help="Surrogate (living relative) FASTA file")
    ap.add_argument("--fasta-b", required=True, help="Target (endangered/extinct) FASTA file")
    ap.add_argument("--genome", default=None, help="Optional genome FASTA for CRISPR scan (defaults to --fasta-a)")
    ap.add_argument("--delta-temp", type=float, default=2.5, help="Warming shock in degrees C (default: 2.5)")
    ap.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    ap.add_argument("--generations", type=int, default=50, help="Population simulation generations (default: 50)")
    ap.add_argument("--replicates", type=int, default=20, help="Paired Monte Carlo replicates (default: 20)")
    ap.add_argument("--founders", type=int, default=12, help="Founder count (default: 12)")
    ap.add_argument("--max-stage-nt", type=int, default=25000, help="Stage locus length cap in nt (default: 25000)")
    args = ap.parse_args()

    try:
        all_passed, rows, total_ms = run_rehearsal(
            fasta_a_path=args.fasta_a,
            fasta_b_path=args.fasta_b,
            delta_temp=args.delta_temp,
            genome_path=args.genome,
            seed=args.seed,
            generations=args.generations,
            replicates=args.replicates,
            founders=args.founders,
            max_stage_nt=args.max_stage_nt,
        )
    except ValueError as exc:
        print(f"STAGE REHEARSAL REFUSED (INVALID INPUT): {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"STAGE REHEARSAL ERROR ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1

    _print_table(rows, total_ms, args.delta_temp, args.seed)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
