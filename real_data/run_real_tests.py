"""Reproducible real-data validation runner for DREAMON.

Executes DREAMON's comparative genomics, CRISPR safety, coupled 4-stage pipeline,
critical habitat (Tarjan), corridor (Dijkstra + Kruskal MST), and FASTA inspector
modules against real public biological & environmental datasets cached under real_data/.

Sources:
  - Ensembl REST API (PanTig1.0, PanLeo1.0, F.catus_Fca126_mat1.0 TRPV3 orthologs & loci)
  - GBIF API v1 (Panthera tigris occurrences in Central India, 20.0-23.5 N, 77.0-81.5 E)
  - Open-Meteo Copernicus DEM Elevation & ERA5 2023 Daily Climate Archive
"""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from features.corridor import feature as corridor
from features.crispr import feature as crispr
from features.critical_habitat import feature as critical_habitat
from features.genomics import feature as genomics
from features.inspector import feature as inspector
from features.pipeline import feature as pipeline

REAL = ROOT / "real_data"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_all(seed: int = 42, replicates: int = 20) -> dict:
    t_start = time.perf_counter()

    tiger_fa_p = REAL / "genomics" / "panthera_tigris_TRPV3_cds.fasta"
    lion_fa_p = REAL / "genomics" / "panthera_leo_TRPV3_cds.fasta"
    cat_fa_p = REAL / "genomics" / "felis_catus_TRPV3_cds.fasta"
    cat_locus_p = REAL / "crispr" / "felis_catus_TRPV3_locus.fasta"
    lion_locus_p = REAL / "crispr" / "panthera_leo_TRPV3_locus.fasta"
    base_grid_p = REAL / "habitat" / "central_india_tiger_baseline_grid.json"
    warm_grid_p = REAL / "habitat" / "central_india_tiger_warmed_grid.json"

    tiger_cds = tiger_fa_p.read_text(encoding="utf-8")
    lion_cds = lion_fa_p.read_text(encoding="utf-8")
    cat_cds = cat_fa_p.read_text(encoding="utf-8")
    cat_locus = cat_locus_p.read_text(encoding="utf-8")
    lion_locus = lion_locus_p.read_text(encoding="utf-8")
    base_grid = json.loads(base_grid_p.read_text(encoding="utf-8"))
    warm_grid = json.loads(warm_grid_p.read_text(encoding="utf-8"))

    # 1. Comparative Genomics: Tiger vs Lion TRPV3
    gen_tl = genomics.run({
        "surrogate_fasta": lion_cds,
        "target_fasta": tiger_cds,
        "kmer": 10,
        "band": 128,
        "seed": seed,
    })

    # 2. Comparative Genomics: Tiger vs Cat TRPV3
    gen_tc = genomics.run({
        "surrogate_fasta": cat_cds,
        "target_fasta": tiger_cds,
        "kmer": 10,
        "band": 128,
        "seed": seed,
    })

    # 3. CRISPR Safety Scan on real 34,454 bp Felis catus TRPV3 genomic locus
    cri_cat = crispr.run({
        "genome_fasta": cat_locus,
        "pam": "NGG",
        "max_mismatches": 4,
        "multiplex_size": 4,
        "scan_mode": "index",
        "seed": seed,
    })

    # 4. Coupled 4-stage pipeline: Tiger vs Cat TRPV3 + Cat genomic locus + +2.5 C
    pipe_tc = pipeline.run({
        "surrogate_fasta": cat_cds,
        "target_fasta": tiger_cds,
        "genome_fasta": cat_locus,
        "kmer": 10,
        "band": 128,
        "delta_t": 2.5,
        "precip_change_pct": -8.0,
        "generations": 50,
        "replicates": replicates,
        "seed": seed,
    })

    # 5. Critical Habitat (Tarjan) on real Central India baseline & +2.5 C grids
    ch_base = critical_habitat.run({"grid": base_grid["suitability_grid"], "suitable_threshold": 0.5})
    ch_warm = critical_habitat.run({"grid": warm_grid["suitability_grid"], "suitable_threshold": 0.5})

    # 6. Wildlife Corridor Planner (Dijkstra + Kruskal) on real Central India baseline & +2.5 C
    cor_base = corridor.run({
        "custom_grid_json": base_grid,
        "corridor_min_hsi": 0.2,
        "min_patch_cells": 3,
        "seed": seed,
    })
    cor_warm = corridor.run({
        "custom_grid_json": warm_grid,
        "corridor_min_hsi": 0.2,
        "min_patch_cells": 3,
        "seed": seed,
    })

    # 7. Inspector IUPAC DNA analysis on real Tiger TRPV3 CDS
    insp_tiger = inspector.inspect_and_simulate({"fasta_text": tiger_cds, "species_id": "tiger"})

    def mdict(res):
        return {m["id"]: {"label": m["label"], "value": m["value"], "unit": m.get("unit", "")}
                for m in res["metrics"]}

    summary = {
        "seed": seed,
        "replicates": replicates,
        "total_wall_s": round(time.perf_counter() - t_start, 2),
        "input_sha256": {
            "panthera_tigris_TRPV3_cds.fasta": sha256_file(tiger_fa_p)[:16],
            "panthera_leo_TRPV3_cds.fasta": sha256_file(lion_fa_p)[:16],
            "felis_catus_TRPV3_cds.fasta": sha256_file(cat_fa_p)[:16],
            "felis_catus_TRPV3_locus.fasta": sha256_file(cat_locus_p)[:16],
            "panthera_leo_TRPV3_locus.fasta": sha256_file(lion_locus_p)[:16],
            "central_india_tiger_baseline_grid.json": sha256_file(base_grid_p)[:16],
            "central_india_tiger_warmed_grid.json": sha256_file(warm_grid_p)[:16],
        },
        "genomics_tiger_vs_lion": {
            "headline": gen_tl["headline"],
            "metrics": mdict(gen_tl),
            "top_nonsynonymous": gen_tl["tables"][0]["rows"][:5],
        },
        "genomics_tiger_vs_cat": {
            "headline": gen_tc["headline"],
            "metrics": mdict(gen_tc),
            "top_nonsynonymous": gen_tc["tables"][0]["rows"][:5],
        },
        "crispr_cat_trpv3_locus": {
            "headline": cri_cat["headline"],
            "metrics": mdict(cri_cat),
            "top_guides": cri_cat["tables"][0]["rows"][:6],
        },
        "coupled_pipeline_tiger_cat": {
            "headline": pipe_tc["headline"],
            "metrics": mdict(pipe_tc),
            "ledger": pipe_tc["tables"][0]["rows"],
        },
        "critical_habitat_central_india": {
            "baseline_metrics": mdict(ch_base),
            "warmed_metrics": mdict(ch_warm),
            "baseline_top_cuts": ch_base["tables"][1]["rows"][:5],
        },
        "corridor_central_india": {
            "baseline_metrics": mdict(cor_base),
            "warmed_metrics": mdict(cor_warm),
            "baseline_routes": cor_base["tables"][0]["rows"] if cor_base.get("tables") else [],
        },
        "inspector_tiger_trpv3": insp_tiger["real_statistics"],
    }
    return summary


if __name__ == "__main__":
    out = run_all()
    out_path = REAL / "real_test_results.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Real-data test suite completed in {out['total_wall_s']}s -> {out_path}")
    print("  Genomics Tiger vs Lion:", out["genomics_tiger_vs_lion"]["metrics"]["GN-M1"],
          out["genomics_tiger_vs_lion"]["metrics"]["GN-M5"])
    print("  Genomics Tiger vs Cat :", out["genomics_tiger_vs_cat"]["metrics"]["GN-M1"],
          out["genomics_tiger_vs_cat"]["metrics"]["GN-M5"])
    print("  CRISPR Cat 34.4kb     :", out["crispr_cat_trpv3_locus"]["metrics"]["CR-M1"],
          out["crispr_cat_trpv3_locus"]["metrics"]["CR-M4"])
    print("  Pipeline extinction   :", out["coupled_pipeline_tiger_cat"]["metrics"]["PL-M6"],
          "->", out["coupled_pipeline_tiger_cat"]["metrics"]["PL-M7"])
    print("  Critical habitat      :", out["critical_habitat_central_india"]["baseline_metrics"]["CH-M1"],
          "->", out["critical_habitat_central_india"]["warmed_metrics"]["CH-M1"])
    print("  Corridor baseline     :", out["corridor_central_india"]["baseline_metrics"]["CO-M2"],
          out["corridor_central_india"]["baseline_metrics"]["CO-M4"])
