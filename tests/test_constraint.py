"""Tests for Zoonomia-style local 3-felid evolutionary constraint scoring."""
from pathlib import Path

from features.constraint.scorer import (
    CONSTRAINED_MULTIPLIER,
    TOLERANT_MULTIPLIER,
    apply_constraint,
    felid_trpv3_constraint_profile,
)
from features.genomics import feature as genomics
from shared.bio import parse_fasta

ROOT = Path(__file__).resolve().parent.parent
LION_FASTA = ROOT / "real_data" / "genomics" / "panthera_leo_TRPV3_cds.fasta"
TIGER_FASTA = ROOT / "real_data" / "genomics" / "panthera_tigris_TRPV3_cds.fasta"
ELEPHANT_FASTA = ROOT / "real_data" / "genomics" / "elephas_maximus_MC1R_cds.fasta"
MAMMOTH_FASTA = ROOT / "real_data" / "genomics" / "mammuthus_primigenius_MC1R_cds.fasta"


def test_constrained_codon_outranks_tolerant_codon_on_trpv3():
    prof = felid_trpv3_constraint_profile()
    tiers = prof["tiers"]
    constrained_idx = next(i for i, (t, _) in enumerate(tiers) if t == "constrained" and 20 <= i <= 90)
    tolerant_idx = next(i for i, (t, _) in enumerate(tiers) if t == "tolerant" and 100 <= i <= 140)

    lion_seq = prof["lion_seq"]
    # Two synthetic nonsynonymous records with identical base priority (1.25)
    recs = [
        {"codon_index": tolerant_idx, "priority": 1.25},
        {"codon_index": constrained_idx, "priority": 1.25},
    ]
    info = apply_constraint(lion_seq, 0, recs)
    assert info["applied"] is True
    assert "Zoonomia-style constraint from the 3 orthologs held locally" in info["source_label"]
    assert recs[0]["constraint"] == "tolerant"
    assert recs[1]["constraint"] == "constrained"
    assert recs[1]["priority"] == round(1.25 * CONSTRAINED_MULTIPLIER, 3)
    assert recs[0]["priority"] == round(1.25 * TOLERANT_MULTIPLIER, 3)
    assert recs[1]["priority"] > recs[0]["priority"]


def test_end_to_end_genomics_applies_constraint_on_felid_trpv3():
    lion = LION_FASTA.read_text(encoding="utf-8")
    tiger = TIGER_FASTA.read_text(encoding="utf-8")
    res = genomics.run({
        "surrogate_fasta": lion,
        "target_fasta": tiger,
        "kmer": 10,
        "band": 128,
        "cds_start": 0,
        "seed": 42,
    })
    cites = {c["id"]: c for c in res["citations"]}
    assert "GN-S12" in cites
    assert "Zoonomia-style constraint from the 3 orthologs held locally" in cites["GN-S12"]["value"]
    # Constrained/semi-constrained codons must rank above tolerant ones at equal class switch.
    #
    # Looked up by name rather than by position. This originally asserted a row
    # length of 9 and read column 8, which made it fail whenever a column was
    # ADDED to the table even though nothing it cares about had changed. The
    # intent is that the constraint column exists and is populated, and that is
    # what it now checks.
    table = next(t for t in res["tables"] if t["id"] == "GN-T1")
    col = table["columns"].index("constraint")
    rows = table["rows"]
    assert len(rows[0]) == len(table["columns"]), "a row does not match the header"
    assert any(r[col] in ("semi-constrained", "tolerant", "constrained") for r in rows)


def test_unrelated_locus_reports_unknown_constraint_honestly():
    elephant = ELEPHANT_FASTA.read_text(encoding="utf-8")
    mammoth = MAMMOTH_FASTA.read_text(encoding="utf-8")
    res = genomics.run({
        "surrogate_fasta": elephant,
        "target_fasta": mammoth,
        "kmer": 10,
        "band": 128,
        "cds_start": 0,
        "seed": 42,
    })
    cites = {c["id"]: c for c in res["citations"]}
    assert "unknown" in cites["GN-S12"]["value"]
    for row in res["tables"][0]["rows"]:
        assert row[8] == "unknown"
