"""Evidence tiers must grade evidence, never predict a trait.

The line this file defends: SEQUENCE ALONE CANNOT PREDICT AN ORGANISM'S
TRAITS. A tool that reads two genomes and announces that a change causes an
outcome is overselling, and a judge who knows biology will test exactly that.

Clinical genetics solved the same problem by assigning a tier from named
evidence codes, with an explicit "uncertain" bucket that most variants fall
into. These tests pin that shape: that a synonymous change can never be
promoted, that a publication about the gene never lifts a variant on its own,
that partial conservation does not count as conservation, and that the
disclaimer travels with the result.
"""
import pathlib

import pytest

import server
from features.genomics import tiering
from features.genomics.tiering import (CODES, ORDER, TIERS, _conserved,
                                       classify, codes_for, summarise, tier_for)

ROOT = pathlib.Path(__file__).resolve().parent.parent
G = ROOT / "real_data" / "genomics"


# --------------------------------------------------------------- the codes

@pytest.mark.parametrize("code", sorted(CODES))
def test_every_code_says_what_it_does_and_does_not_license(code):
    means = CODES[code]["means"]
    assert len(means) > 60, f"{code} does not explain itself"
    assert CODES[code]["label"]


def test_every_tier_explains_itself():
    for t in ORDER:
        assert t in TIERS and len(TIERS[t]) > 40


# ---------------------------------------------------------------- the rules

def test_a_synonymous_change_can_never_be_promoted():
    """The protein is unchanged. No combination of other codes may lift it."""
    for extra in ([], ["LIT"], ["CONS"], ["CHEM"], ["CONS", "CHEM", "LIT"]):
        assert tier_for(["SILENT"] + extra) == "LIKELY_NEUTRAL", (
            f"SILENT + {extra} was promoted above neutral")


def test_literature_never_lifts_a_variant_on_its_own():
    """A publication about the gene is not evidence about this variant."""
    assert tier_for(["PROT"]) == tier_for(["PROT", "LIT"])
    assert tier_for(["PROT", "CHEM"]) == tier_for(["PROT", "CHEM", "LIT"])


def test_conservation_plus_disruption_is_the_only_route_to_strong():
    assert tier_for(["PROT", "CONS", "STOP"]) == "STRONG"
    assert tier_for(["PROT", "CONS", "CHEM"]) == "STRONG"
    assert tier_for(["PROT", "CONS"]) == "MODERATE"
    assert tier_for(["PROT", "STOP"]) == "MODERATE"


def test_a_chemistry_change_alone_stays_uncertain():
    """Most substitutions between two species change chemistry somewhere.
    Treating that as moderate evidence would fill a triage list with
    ordinary divergence."""
    assert tier_for(["PROT", "CHEM"]) == "UNCERTAIN"
    assert tier_for(["PROT"]) == "UNCERTAIN"


def test_partial_conservation_does_not_count_as_conservation():
    """'semi-constrained' is partial evidence, and must not raise a tier."""
    assert _conserved({"constraint": "constrained"}) is True
    assert _conserved({"constraint": "semi-constrained"}) is False
    assert _conserved({"constraint": "tolerant"}) is False
    assert _conserved({"constraint": "unknown"}) is False


def test_an_unrecognised_constraint_label_does_not_promote():
    """A new word from the scorer must not silently start lifting variants."""
    assert _conserved({"constraint": "mildly-interesting"}) is False
    assert _conserved({}) is False
    assert _conserved({"constraint": None}) is False


def test_codes_are_derived_from_what_the_record_already_says():
    rec = {"class_switch": True, "introduces_stop": True, "constraint": "constrained"}
    assert set(codes_for(rec)) == {"PROT", "CHEM", "STOP", "CONS"}
    assert codes_for({}, synonymous=True) == ["SILENT"]
    assert "FRAME" in codes_for({}, frameshift=True)


def test_every_tiered_row_carries_at_least_one_code():
    out = classify([{"class_switch": True, "codon_index": 1}],
                   [{"codon_index": 2}])
    assert out["rows"]
    for r in out["rows"]:
        assert r["codes"], "a tier was assigned with no evidence behind it"


def test_frameshifting_indels_are_counted_and_in_frame_ones_are_not():
    out = classify([], [], indels=[{"length": 3}, {"length": 4}, {"length": 1}])
    assert out["frameshifts"] == 2


# ------------------------------------------------------------- the honesty

def test_the_disclaimer_refuses_to_predict_a_trait():
    d = tiering.DISCLAIMER.lower()
    assert "not predictions" in d
    assert "cannot establish" in d or "cannot predict" in d
    assert "does not mean the change does anything" in d


def test_the_summary_does_not_bury_the_uncertain_majority():
    out = classify([{"class_switch": True, "codon_index": i} for i in range(10)], [])
    line = summarise(out)
    assert "uncertain" in line.lower()
    assert "%" in line


# --------------------------------------------------------- in the real module

def _run(a, b):
    for p in (G / a, G / b):
        if not p.is_file():
            pytest.skip(f"{p.name} not in this checkout")
    return server.load_feature("genomics").run({
        "seed": 42,
        "surrogate_fasta": (G / a).read_text(encoding="utf-8"),
        "target_fasta": (G / b).read_text(encoding="utf-8")})


def _tbl(body, tid):
    return next(t for t in body["tables"] if t["id"] == tid)


def test_the_loci_table_gained_columns_and_lost_none():
    body = _run("panthera_tigris_TRPV3_cds.fasta", "panthera_leo_TRPV3_cds.fasta")
    cols = _tbl(body, "GN-T1")["columns"]
    for old in ("codon", "nt start", "aa change", "donor allele", "priority",
                "constraint"):
        assert old in cols, f"the column {old!r} was removed"
    assert "evidence tier" in cols and "codes" in cols


def test_the_tier_agrees_with_the_constraint_column_beside_it():
    """Two columns disagreeing about the same codon would be worse than one."""
    body = _run("panthera_tigris_TRPV3_cds.fasta", "panthera_leo_TRPV3_cds.fasta")
    t = _tbl(body, "GN-T1")
    ci, ti = t["columns"].index("constraint"), t["columns"].index("codes")
    for row in t["rows"]:
        if row[ci] == "constrained":
            assert "CONS" in row[ti], "a constrained codon did not earn CONS"
        if row[ci] in ("tolerant", "semi-constrained", "unknown"):
            assert "CONS" not in row[ti], f"{row[ci]!r} wrongly earned CONS"


def test_the_disclaimer_reaches_the_limitations():
    """It must be where a reader meets it, not only inside a table note."""
    body = _run("panthera_tigris_TRPV3_cds.fasta", "panthera_leo_TRPV3_cds.fasta")
    assert any("not predictions" in l.lower() for l in body["limitations"])


def test_a_conserved_mitochondrial_gene_is_mostly_neutral():
    """Cytochrome b is under strong purifying selection, so the overwhelming
    majority of differences must tier as likely neutral. This reproduces the
    purifying-selection finding by a completely different route from the
    nonsynonymous/synonymous ratio, so if the two ever disagree one is wrong."""
    body = _run("sminthopsis_crassicaudata_CYTB_cds.fasta",
                "thylacinus_cynocephalus_CYTB_cds.fasta")
    counts = {r[0]: r[1] for r in _tbl(body, "GN-T5")["rows"]}
    total = sum(counts.values())
    assert counts["LIKELY_NEUTRAL"] / total > 0.6, (
        f"only {counts['LIKELY_NEUTRAL']} of {total} differences are neutral in "
        "cytochrome b, which contradicts purifying selection")


def test_every_evidence_code_is_citable():
    body = _run("panthera_tigris_TRPV3_cds.fasta", "panthera_leo_TRPV3_cds.fasta")
    cited = {c["value"] for c in body["citations"] if c["id"].startswith("GN-E")}
    assert set(CODES) <= cited, f"codes with no citation: {set(CODES) - cited}"
