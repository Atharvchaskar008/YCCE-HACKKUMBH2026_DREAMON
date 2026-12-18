"""Verification tests for Woolly Mammoth MC1R preset and ancient-DNA damage profiling."""
import json
from pathlib import Path

import server
from features.genomics import feature as genomics
from shared.bio import parse_fasta, translate

ROOT = Path(__file__).resolve().parent.parent
MAMMOTH_FASTA = ROOT / "real_data" / "genomics" / "mammuthus_primigenius_MC1R_cds.fasta"
ELEPHANT_FASTA = ROOT / "real_data" / "genomics" / "elephas_maximus_MC1R_cds.fasta"
TIGER_FASTA = ROOT / "real_data" / "genomics" / "panthera_tigris_TRPV3_cds.fasta"
LION_FASTA = ROOT / "real_data" / "genomics" / "panthera_leo_TRPV3_cds.fasta"
ANCIENT_DIR = ROOT / "data" / "ancient"


def test_mammoth_and_elephant_mc1r_cds_and_protein_parity():
    m_recs = parse_fasta(MAMMOTH_FASTA.read_text(encoding="utf-8"))
    e_recs = parse_fasta(ELEPHANT_FASTA.read_text(encoding="utf-8"))
    assert len(m_recs) == 1 and len(e_recs) == 1

    _, m_cds = m_recs[0]
    _, e_cds = e_recs[0]
    assert len(m_cds) == 954
    assert len(e_cds) == 954
    assert m_cds.startswith("ATG") and e_cds.startswith("ATG")

    m_prot = translate(m_cds).rstrip("*")
    e_prot = translate(e_cds).rstrip("*")
    assert len(m_prot) == 317
    assert len(e_prot) == 317
    assert "*" not in m_prot and "*" not in e_prot

    # Verify published Mammuthus primigenius haplotype 2 (DQ648859.1) MC1R substitutions
    # at 1-based residues 67 (Arg->Cys) and 301 (Arg->Ser) relative to Elephas maximus (DQ648866.1)
    assert e_prot[66] == "R" and m_prot[66] == "C"
    assert e_prot[300] == "R" and m_prot[300] == "S"


def test_mammoth_vs_elephant_preset_runs_compare_orthologs():
    preset = next(p for p in server.PRESETS["genomics"] if p["id"] == "mammoth-vs-elephant")
    assert "(real, NCBI)" in preset["label"]
    assert "DQ648859.1" in preset["note"] and "DQ648866.1" in preset["note"]

    surrogate = (ROOT / preset["fields"]["surrogate_fasta"]).read_text(encoding="utf-8")
    target = (ROOT / preset["fields"]["target_fasta"]).read_text(encoding="utf-8")
    res = genomics.run({
        "surrogate_fasta": surrogate,
        "target_fasta": target,
        "kmer": 10,
        "band": 128,
        "cds_start": 0,
        "seed": 20260101,
    })

    metrics = {m["id"]: m["value"] for m in res["metrics"]}
    assert metrics["GN-M1"] == 99.371
    assert metrics["GN-M5"] == 5
    assert metrics["GN-M6"] == 1
    assert res["citations"]
    gates = {g["id"]: g for g in res["gates"]}
    assert gates["molecular-comparison"]["state"] == "partial"
    assert gates["molecular-comparison"].get("evidence")


def test_modern_pair_shows_no_damage_signature():
    """Tiger vs lion is modern on both sides. A damage detector that fires here
    is detecting noise, not chemistry."""
    lion = LION_FASTA.read_text(encoding="utf-8")
    tiger = TIGER_FASTA.read_text(encoding="utf-8")
    res = genomics.run({
        "surrogate_fasta": lion,
        "target_fasta": tiger,
        "kmer": 10,
        "band": 128,
        "seed": 42,
    })
    metrics = {m["id"]: m["value"] for m in res["metrics"]}
    assert metrics["GN-M20"] == 0
    assert metrics["GN-M21"] == 0
    assert metrics["GN-M23"] == 0
    assert metrics["GN-M24"] == metrics["GN-M1"]


def test_synthetic_ancient_fragment_deamination_decay_and_correction():
    ref = (ANCIENT_DIR / "SYNTHETIC_elephant_mc1r_120bp_ref.fasta").read_text(encoding="utf-8")
    dmg = (ANCIENT_DIR / "SYNTHETIC_mammoth_mc1r_120bp_damaged.fasta").read_text(encoding="utf-8")
    truth = json.loads((ANCIENT_DIR / "ground_truth.json").read_text(encoding="utf-8"))

    res = genomics.run({
        "surrogate_fasta": ref,
        "target_fasta": dmg,
        "kmer": 10,
        "band": 64,
        "cds_start": 0,
        "seed": 42,
    })
    metrics = {m["id"]: m["value"] for m in res["metrics"]}
    assert metrics["GN-M20"] == len(truth["planted_5p_ct_positions_0based"])
    assert metrics["GN-M21"] == len(truth["planted_3p_ga_positions_0based"])
    assert metrics["GN-M23"] == truth["expected_reclassified_count"]
    assert isinstance(metrics["GN-M22"], float) and metrics["GN-M22"] > 1.0
    assert metrics["GN-M24"] > metrics["GN-M1"]
    assert metrics["GN-M24"] == 99.167

    decay_chart = next(c for c in res["charts"] if c["id"] == "GN-C3")
    pts = decay_chart["series"][0]["points"]
    assert pts[0][0] == 1 and pts[0][1] == 100.0
    assert any("statistical signature consistent with post-mortem deamination" in lim
               for lim in res["limitations"])
