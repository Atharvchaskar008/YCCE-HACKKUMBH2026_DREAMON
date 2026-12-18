"""Integration checks verifying DREAMON executes cleanly on real Ensembl and GBIF/ERA5 inputs."""
import json
from pathlib import Path

from features.corridor import feature as corridor
from features.crispr import feature as crispr
from features.critical_habitat import feature as critical_habitat
from features.genomics import feature as genomics
from features.inspector import feature as inspector
from features.pipeline import feature as pipeline

REAL = Path(__file__).resolve().parent.parent / "real_data"


def test_real_ensembl_genomics_and_phylogeny_order():
    tiger = (REAL / "genomics" / "panthera_tigris_TRPV3_cds.fasta").read_text(encoding="utf-8")
    lion = (REAL / "genomics" / "panthera_leo_TRPV3_cds.fasta").read_text(encoding="utf-8")
    cat = (REAL / "genomics" / "felis_catus_TRPV3_cds.fasta").read_text(encoding="utf-8")

    g_tl = genomics.run({"surrogate_fasta": lion, "target_fasta": tiger, "kmer": 10, "band": 128})
    g_tc = genomics.run({"surrogate_fasta": cat, "target_fasta": tiger, "kmer": 10, "band": 128})

    id_tl = next(m["value"] for m in g_tl["metrics"] if m["id"] == "GN-M1")
    id_tc = next(m["value"] for m in g_tc["metrics"] if m["id"] == "GN-M1")
    # Biological sanity: Panthera tigris is closer to Panthera leo than to Felis catus
    assert id_tl > id_tc > 90.0
    assert g_tl["citations"] and g_tc["citations"]


def test_real_crispr_and_coupled_pipeline():
    tiger = (REAL / "genomics" / "panthera_tigris_TRPV3_cds.fasta").read_text(encoding="utf-8")
    cat = (REAL / "genomics" / "felis_catus_TRPV3_cds.fasta").read_text(encoding="utf-8")
    cat_locus = (REAL / "crispr" / "felis_catus_TRPV3_locus.fasta").read_text(encoding="utf-8")

    cri = crispr.run({"genome_fasta": cat_locus, "pam": "NGG", "max_mismatches": 4, "seed": 42})
    pam_count = next(m["value"] for m in cri["metrics"] if m["id"] == "CR-M1")
    assert pam_count > 1000

    res = pipeline.run({
        "surrogate_fasta": cat,
        "target_fasta": tiger,
        "genome_fasta": cat_locus,
        "kmer": 10,
        "band": 128,
        "delta_t": 2.5,
        "replicates": 10,
        "seed": 42,
    })
    m = {x["id"]: x["value"] for x in res["metrics"]}
    assert m["PL-M1"] > 0
    assert m["PL-M2"] >= 1
    assert m["PL-M7"] < m["PL-M6"]


def test_real_central_india_habitat_connectivity_and_inspector():
    base = json.loads((REAL / "habitat" / "central_india_tiger_baseline_grid.json").read_text(encoding="utf-8"))
    warm = json.loads((REAL / "habitat" / "central_india_tiger_warmed_grid.json").read_text(encoding="utf-8"))

    ch_b = critical_habitat.run({"grid": base["suitability_grid"], "suitable_threshold": 0.5})
    ch_w = critical_habitat.run({"grid": warm["suitability_grid"], "suitable_threshold": 0.5})
    b_suit = next(m["value"] for m in ch_b["metrics"] if m["id"] == "CH-M1")
    w_suit = next(m["value"] for m in ch_w["metrics"] if m["id"] == "CH-M1")
    assert b_suit > w_suit > 0

    cor_b = corridor.run({"custom_grid_json": base, "corridor_min_hsi": 0.2, "min_patch_cells": 3})
    links = next(m["value"] for m in cor_b["metrics"] if m["id"] == "CO-M2")
    assert links >= 1

    tiger = (REAL / "genomics" / "panthera_tigris_TRPV3_cds.fasta").read_text(encoding="utf-8")
    insp = inspector.inspect_and_simulate({"fasta_text": tiger, "species_id": "tiger"})
    assert insp["real_statistics"]["sequence_length"] == 2355
    assert insp["real_statistics"]["counts"]["ambiguous_total"] == 0
