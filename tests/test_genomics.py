"""Comparative genomics: planted-truth recovery and input validation."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from features.genomics import feature as genomics  # noqa: E402
from shared.bio import banded_nw, minimizer_anchors, naive_nw, parse_fasta, translate  # noqa: E402

TRUTH = json.loads((ROOT / "data" / "genomics" / "ground_truth.json").read_text(encoding="utf-8"))


def test_recovers_every_planted_nonsynonymous_locus():
    """GATE: the engine must rediscover all planted functional edits by coordinate."""
    r = genomics.run({"seed": 42})
    got = {row[1] for row in r["tables"][0]["rows"]}
    want = {d["nt_start"] for d in TRUTH["nonsynonymous"]}
    missing = want - got
    assert not missing, f"missed planted nonsynonymous loci at nt {sorted(missing)}"


def test_separates_synonymous_drift():
    r = genomics.run({"seed": 42})
    syn = next(m["value"] for m in r["metrics"] if m["id"] == "GN-M6")
    nonsyn = next(m["value"] for m in r["metrics"] if m["id"] == "GN-M5")
    assert nonsyn == len(TRUTH["nonsynonymous"])
    # one planted synonymous change can be absorbed by an indel shifting the frame
    assert syn >= TRUTH["meta"]["counts"]["synonymous"] - 2


def test_donor_alleles_are_the_surrogate_codon():
    r = genomics.run({"seed": 42})
    for row in r["tables"][0]["rows"]:
        surrogate_codon, donor = row[2], row[6]
        assert donor == surrogate_codon, "donor allele must be the healthy surrogate codon"


def test_banded_and_naive_agree():
    a = parse_fasta((ROOT / "data/genomics/surrogate_locus.fasta").read_text())[0][1]
    b = parse_fasta((ROOT / "data/genomics/target_locus.fasta").read_text())[0][1]
    diag, _, _ = minimizer_anchors(a, b, 12)
    (ba, bb), bs = banded_nw(a, b, band=48, anchor_diag=diag)
    (na, nb), ns = naive_nw(a, b)
    assert (ba, bb) == (na, nb)
    assert bs == ns


def test_gate_is_met_with_evidence():
    r = genomics.run({"seed": 42})
    g = next(x for x in r["gates"] if x["id"] == "molecular-comparison")
    assert g["state"] == "met"
    assert "12/12" in g["evidence"]


# ---- negative paths
def test_rejects_protein_fasta():
    with pytest.raises(ValueError, match="non-nucleotide"):
        genomics.run({"seed": 1, "surrogate_fasta": ">p\nMKVLAAGIVGL\n",
                      "target_fasta": ">q\nMKVLAAGIVGL\n"})


def test_rejects_missing_header():
    with pytest.raises(ValueError, match="'>' header"):
        genomics.run({"seed": 1, "surrogate_fasta": "ACGTACGTACGT",
                      "target_fasta": ">q\nACGT\n"})


def test_rejects_too_short():
    with pytest.raises(ValueError, match="at least 60 nt"):
        genomics.run({"seed": 1, "surrogate_fasta": ">a\nACGTACGT\n",
                      "target_fasta": ">b\nACGTACGT\n"})


def test_rejects_bad_kmer():
    with pytest.raises(ValueError, match="kmer must be"):
        genomics.run({"seed": 1, "kmer": 99})


def test_rejects_unrelated_sequences():
    a = ">a\n" + "A" * 200 + "\n"
    b = ">b\n" + "C" * 200 + "\n"
    with pytest.raises(ValueError, match="no shared"):
        genomics.run({"seed": 1, "surrogate_fasta": a, "target_fasta": b, "kmer": 12})


def test_translate_known_codons():
    assert translate("ATGAAATAG") == "MK*"
