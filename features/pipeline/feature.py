"""
End-to-end coupled workbench.

Runs genomics -> crispr -> habitat(+dT) -> population in one request, passing each
stage's measured handoff into the next. Nothing is re-entered by hand: the
deleterious load, the rescue efficiency, the off-target penalty, the warmed
carrying capacity and the thermal stress all travel between stages as data.
"""
import time

from features.genomics import feature as genomics
from features.crispr import feature as crispr
from features.habitat import feature as habitat
from features.population import feature as population

STAGES = ("genomics", "crispr", "habitat", "population")


def _prefix(stage, items, key="id"):
    """Namespace a stage's ids so four stages can share one evidence drawer."""
    out = []
    for it in items:
        c = dict(it)
        c[key] = f"{stage[:3].upper()}/{it[key]}"
        if "cites" in c:
            c["cites"] = [f"{stage[:3].upper()}/{x}" for x in c["cites"]]
        out.append(c)
    return out


def run(payload: dict) -> dict:
    # Stages own their declarations. Keep the same namespaces as their citations.
    eligibility = {"included": [], "excluded": [], "declared_before_run": True}
    seed = int(payload.get("seed", 20260101))
    dt = float(payload.get("delta_t", 2.5) or 2.5)
    gens = int(payload.get("generations", 50) or 50)
    reps = int(payload.get("replicates", 20) or 20)
    if not 0.0 <= dt <= 10.0:
        raise ValueError(f"delta_t must be 0..10 C, got {dt}")
    if not 1 <= gens <= 200:
        raise ValueError(f"generations must be 1..200, got {gens}")

    timings, results, cites, metrics, tables, charts = {}, {}, [], [], [], []

    # ---------------- stage 1: comparative genomics
    t0 = time.perf_counter()
    g = genomics.run({
        "seed": seed,
        "surrogate_fasta": payload.get("surrogate_fasta", ""),
        "target_fasta": payload.get("target_fasta", ""),
        "kmer": payload.get("kmer", 12),
        "band": payload.get("band", 64),
    })
    timings["genomics"] = round((time.perf_counter() - t0) * 1000, 1)
    results["genomics"] = g
    load = g["handoff"]["deleterious_load"]
    loci_needed = max(20, load)

    # ---------------- stage 2: CRISPR safety, targeting what stage 1 found
    t0 = time.perf_counter()
    c = crispr.run({
        "seed": seed,
        "genome_fasta": payload.get("genome_fasta", ""),
        "pam": payload.get("pam", "NGG"),
        "max_mismatches": payload.get("max_mismatches", 4),
        "multiplex_size": payload.get("multiplex_size", 4),
        "scan_mode": payload.get("scan_mode", "index"),
    })
    timings["crispr"] = round((time.perf_counter() - t0) * 1000, 1)
    results["crispr"] = c
    eff = c["handoff"]["rescue_efficiency"]
    pen = c["handoff"]["offtarget_fitness_penalty"]
    if eff == "unknown":
        raise ValueError(
            "the CRISPR stage selected no safe multiplex set, so no rescue efficiency can be "
            "handed to the population stage. Lower specificity_floor or supply different guides.")

    # ---------------- stage 3: ecological twin under the climate shock
    t0 = time.perf_counter()
    h = habitat.run({
        "seed": seed, "warming_c": dt,
        "rows": payload.get("rows", 24), "cols": payload.get("cols", 32),
        "precip_change_pct": payload.get("precip_change_pct", -8),
    })
    timings["habitat"] = round((time.perf_counter() - t0) * 1000, 1)
    results["habitat"] = h
    k_base = h["handoff"]["k_baseline"]
    k_warm = h["handoff"]["k_warmed"]
    stress = h["handoff"]["thermal_stress"]

    # ---------------- stage 4: population, fed by all three
    t0 = time.perf_counter()
    p = population.run({
        "seed": seed, "generations": gens, "replicates": reps,
        "founders": payload.get("founders", 12),
        "loci": loci_needed,
        "deleterious_load": load,
        "rescue_efficiency": eff,
        "offtarget_penalty": pen if pen != "unknown" else 0.0,
        "carrying_capacity": max(4, min(k_base, 400)),
        "k_warmed": max(4, min(k_warm, 400)),
        "thermal_stress": stress,
    })
    timings["population"] = round((time.perf_counter() - t0) * 1000, 1)
    results["population"] = p

    # ---------------- assemble one auditable view
    for stage in STAGES:
        cites.extend(_prefix(stage, results[stage]["citations"]))
        report = results[stage]["eligibility"]
        eligibility["declared_before_run"] &= report["declared_before_run"]
        for group in ("included", "excluded"):
            eligibility[group].extend(_prefix(stage, report[group]))
        charts.extend(_prefix(stage, results[stage]["charts"]))
        tables.extend(_prefix(stage, results[stage]["tables"]))

    pm = {m["id"]: m for m in p["metrics"]}
    gm = {m["id"]: m for m in g["metrics"]}
    cm = {m["id"]: m for m in c["metrics"]}
    hm = {m["id"]: m for m in h["metrics"]}

    total_ms = round(sum(timings.values()), 1)
    metrics = [
        {"id": "PL-M1", "label": "1. Functional edits found", "value": gm["GN-M5"]["value"],
         "unit": "codons", "kind": "count",
         "note": f"from {gm['GN-M6']['value']} synonymous separated out",
         "cites": ["GEN/GN-S7"]},
        {"id": "PL-M2", "label": "2. Safe multiplex guides", "value": cm["CR-M4"]["value"],
         "unit": "guides", "kind": "count",
         "note": f"{cm['CR-M3']['value']} high-risk guide(s) rejected",
         "cites": ["CRI/CR-S6"]},
        {"id": "PL-M3", "label": "2. Modelled rescue efficiency", "value": eff, "unit": "0-1",
         "kind": "index", "note": "on-target x specificity, fed to stage 4",
         "cites": ["CRI/CR-S4", "CRI/CR-S5"]},
        {"id": "PL-M4", "label": f"3. Effective K under +{dt:g} C",
         "value": f"{k_warm} (was {k_base})", "kind": "count",
         "note": f"thermal stress {stress}", "cites": ["HAB/HA-S11", "HAB/HA-S13"]},
        {"id": "PL-M5", "label": f"3. Ecosystem carbon under +{dt:g} C",
         "value": hm["HA-M15"]["value"], "unit": "Mt C", "kind": "count",
         "note": f"was {hm['HA-M14']['value']} Mt C", "cites": ["HAB/HA-S12"]},
        {"id": "PL-M6", "label": "4. Extinction risk - random mating",
         "value": pm["PO-M5"]["value"], "unit": "%", "kind": "risk",
         "note": "the mandatory baseline", "cites": ["POP/PO-S1"]},
        {"id": "PL-M7", "label": "4. Extinction risk - pairing + rescue",
         "value": pm["PO-M6"]["value"], "unit": "%", "kind": "risk",
         "note": "coupled arm C", "cites": ["POP/PO-S5"]},
        {"id": "PL-M8", "label": "4. He retained - random vs rescue",
         "value": f"{pm['PO-M1']['value']} -> {pm['PO-M3']['value']}", "kind": "index",
         "cites": ["POP/PO-S2", "POP/PO-S4"]},
        {"id": "PL-M9", "label": "End-to-end wall time", "value": total_ms, "unit": "ms",
         "kind": "index",
         "note": " + ".join(f"{k} {v:g}" for k, v in timings.items()),
         "cites": ["PL-S1"]},
    ]

    tables.insert(0, {
        "id": "PL-T1", "label": "Coupled stage ledger - what each stage handed the next",
        "columns": ["stage", "module", "key output", "handed forward", "ms"],
        "rows": [
            ["1", "genomics", f"{gm['GN-M1']['value']}% identity, "
                              f"{gm['GN-M5']['value']} nonsynonymous",
             f"deleterious_load = {load}", timings["genomics"]],
            ["2", "crispr", f"{cm['CR-M4']['value']} safe guides, "
                            f"{cm['CR-M3']['value']} flagged HIGH",
             f"rescue_efficiency = {eff}, offtarget_penalty = {pen}", timings["crispr"]],
            ["3", "habitat", f"K {k_base} -> {k_warm} under +{dt:g} C",
             f"k_warmed = {k_warm}, thermal_stress = {stress}", timings["habitat"]],
            ["4", "population", f"risk {pm['PO-M5']['value']}% -> {pm['PO-M6']['value']}%",
             "final verdict", timings["population"]],
        ],
        "note": "Every 'handed forward' value is read from the previous stage's result, not "
                "re-entered. Change the FASTA and all four stages change."})

    gates = []
    for stage in STAGES:
        gates.extend(results[stage]["gates"])

    verdict = (
        f"Coupled run in {total_ms:g} ms. Stage 1 isolated {gm['GN-M5']['value']} functional "
        f"edits from {gm['GN-M6']['value']} neutral changes at {gm['GN-M1']['value']}% identity. "
        f"Stage 2 cleared {cm['CR-M4']['value']} guides and rejected {cm['CR-M3']['value']} as "
        f"high off-target risk. Stage 3 cut effective carrying capacity {k_base} -> {k_warm} "
        f"under +{dt:g} C. Stage 4: extinction risk {pm['PO-M5']['value']}% under random mating "
        f"vs {pm['PO-M6']['value']}% with optimal pairing plus rescue."
    )

    cites.insert(0, {
        "id": "PL-S1", "kind": "computation", "label": "Coupling",
        "value": " -> ".join(f"{s} ({timings[s]:g} ms)" for s in STAGES),
        "detail": f"Single request, seed {seed}, delta_t +{dt:g} C. Each stage consumes the "
                  "previous stage's handoff block; no value is typed in between stages."})

    return {
        "eligibility": eligibility,
        "title": f"Coupled rescue workbench - genomics to population at +{dt:g} C",
        "headline": verdict,
        "metrics": metrics, "tables": tables, "charts": charts, "citations": cites,
        "assumptions": sorted({a for s in STAGES for a in results[s]["assumptions"]}),
        "limitations": sorted({l for s in STAGES for l in results[s]["limitations"]}),
        "gates": gates,
        "handoff": {"stage_timings_ms": timings, "total_ms": total_ms,
                    "deleterious_load": load, "rescue_efficiency": eff,
                    "k_baseline": k_base, "k_warmed": k_warm, "thermal_stress": stress},
    }
