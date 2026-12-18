"""The genetic code must match the sequence, and be chosen by measurement.

The problem statement is titled for endangered AND EXTINCT species. Ancient and
museum DNA is overwhelmingly mitochondrial - a cell carries hundreds of copies
of the mitochondrial genome against two of the nuclear one, so it is what
survives in a thylacine pelt or a mammoth bone.

The vertebrate mitochondrial code differs from the nuclear one in four codons,
and TGA is the dangerous one: nuclear STOP, mitochondrial tryptophan. Read a
mitochondrial gene with the nuclear table and an entirely intact protein comes
out littered with stop codons, the open-reading-frame search locks onto a short
spurious frame, and the synonymous / nonsynonymous split - the thing worth 30
points on the sheet - becomes meaningless.

That is not hypothetical. Before this was fixed, thylacine against fat-tailed
dunnart reported 122 nonsynonymous against 10 synonymous changes, a ratio of
12.2. Cytochrome b is one of the most conserved proteins in the mitochondrial
genome; a ratio above 1 is backwards for it. The correct answer is 0.223.
"""
from pathlib import Path

import pytest

import server
from shared.bio import (GENETIC_CODES, MITO_VERTEBRATE_TABLE, CODON_TABLE,
                        genetic_code, longest_orf, parse_fasta, translate)
from shared.envelope import wrap

ROOT = Path(__file__).resolve().parent.parent
G = ROOT / "real_data" / "genomics"

THYLACINE = G / "thylacinus_cynocephalus_CYTB_cds.fasta"
DUNNART = G / "sminthopsis_crassicaudata_CYTB_cds.fasta"
TIGER = G / "panthera_tigris_TRPV3_cds.fasta"
LION = G / "panthera_leo_TRPV3_cds.fasta"


# ---------------------------------------------------------------- the table

def test_the_four_codons_that_differ():
    diffs = {c for c in CODON_TABLE if MITO_VERTEBRATE_TABLE[c] != CODON_TABLE[c]}
    assert diffs == {"TGA", "ATA", "AGA", "AGG"}
    assert MITO_VERTEBRATE_TABLE["TGA"] == "W", "TGA is tryptophan in mitochondria"
    assert CODON_TABLE["TGA"] == "*", "TGA is a stop in the nuclear code"
    assert MITO_VERTEBRATE_TABLE["AGA"] == "*"


def test_an_unknown_code_is_refused_rather_than_guessed():
    """Falling back to the standard table on a typo would silently
    mistranslate a mitochondrial gene."""
    with pytest.raises(ValueError):
        genetic_code("mitochondrial")          # not the registered name
    with pytest.raises(ValueError):
        genetic_code("")


def test_translate_still_defaults_to_the_nuclear_code():
    """Every existing caller must be unaffected."""
    seq = "ATGTGAAGAATATAA"
    assert translate(seq) == translate(seq, code="standard")
    assert translate(seq)[1] == "*", "TGA must still stop under the default"
    assert translate(seq, code="vertebrate_mitochondrial")[1] == "W"


# ------------------------------------------------------------ real sequences

def _seq(path):
    if not path.is_file():
        pytest.skip(f"{path.name} not in this checkout")
    return parse_fasta(path.read_text(encoding="utf-8"))[0][1]


def test_the_thylacine_gene_is_intact_under_the_mitochondrial_code():
    """Zero internal stops is the proof the table is right."""
    for path in (THYLACINE, DUNNART):
        prot = translate(_seq(path), 0, code="vertebrate_mitochondrial").rstrip("*")
        assert prot.count("*") == 0, (
            f"{path.name} has internal stops under the mitochondrial code, "
            "so either the sequence or the table is wrong")
        assert len(prot) == 381, "cytochrome b is 381 aa in these marsupials"
        assert prot.startswith("M")


def test_the_nuclear_code_visibly_breaks_the_same_gene():
    """The control. If this ever passes cleanly, the test above proves nothing."""
    prot = translate(_seq(THYLACINE), 0).rstrip("*")
    assert prot.count("*") > 5, (
        "the nuclear code should scatter stops through a mitochondrial gene; "
        "if it does not, this fixture is not mitochondrial")


def test_orf_search_needs_the_right_code():
    """Hunting a frame with the wrong table finds a short spurious one."""
    seq = _seq(THYLACINE)
    _, _, nuclear = longest_orf(seq)
    _, _, mito = longest_orf(seq, code="vertebrate_mitochondrial")
    assert len(mito) > len(nuclear), (
        "the mitochondrial table should recover a longer reading frame")


# ------------------------------------------------------- end to end, in genomics

def _run(a, b):
    mod = server.load_feature("genomics")
    pay = {"surrogate_fasta": a.read_text(encoding="utf-8"),
           "target_fasta": b.read_text(encoding="utf-8"), "seed": 42}
    return wrap("genomics", 42, pay, mod.run(pay), 1)


def _metric(r, mid):
    return next(m["value"] for m in r["metrics"] if m["id"] == mid)


def _code(r):
    c = next((x for x in r["citations"] if x["id"] == "GN-S0"), None)
    assert c is not None, "the run does not report which genetic code it used"
    return c["value"]


def test_an_extinct_mitochondrial_pair_selects_the_mitochondrial_code():
    for p in (THYLACINE, DUNNART):
        if not p.is_file():
            pytest.skip("extinct-species pair not in this checkout")
    r = _run(DUNNART, THYLACINE)
    assert _code(r) == "vertebrate_mitochondrial"


def test_cytochrome_b_shows_purifying_selection():
    """The biological check, and the one that caught the bug.

    Cytochrome b is highly conserved, so most differences between two species
    must be silent. A nonsynonymous/synonymous ratio above 1 means the frame or
    the table is wrong, whatever the identity figure says.
    """
    for p in (THYLACINE, DUNNART):
        if not p.is_file():
            pytest.skip("extinct-species pair not in this checkout")
    r = _run(DUNNART, THYLACINE)
    ratio = _metric(r, "GN-M7")
    assert ratio < 1.0, (
        f"nonsyn/syn is {ratio} for cytochrome b, which is backwards for a "
        "protein under strong purifying selection - the reading frame or the "
        "genetic code is wrong")
    assert _metric(r, "GN-M6") > _metric(r, "GN-M5"), "expected more silent changes"


def test_a_nuclear_pair_is_completely_unaffected():
    """The regression guard: adding mitochondrial support must not move a
    single number on the runs we already report."""
    for p in (TIGER, LION):
        if not p.is_file():
            pytest.skip("felid pair not in this checkout")
    r = _run(TIGER, LION)
    assert _code(r) == "standard"
    assert _metric(r, "GN-M1") == 98.386
    assert _metric(r, "GN-M5") == 20
    assert _metric(r, "GN-M6") == 9


def test_the_run_says_which_code_it_used_and_why():
    """A silent choice between two genetic codes would be unauditable."""
    for p in (TIGER, LION):
        if not p.is_file():
            pytest.skip("felid pair not in this checkout")
    c = next(x for x in _run(TIGER, LION)["citations"] if x["id"] == "GN-S0")
    assert "stop codon" in c["note"].lower()
    assert "measurement" in c["value"].lower() or "measurement" in c["note"].lower()


def test_an_unknown_declared_code_is_refused():
    mod = server.load_feature("genomics")
    with pytest.raises(ValueError):
        mod.run({"surrogate_fasta": TIGER.read_text(encoding="utf-8"),
                 "target_fasta": LION.read_text(encoding="utf-8"),
                 "genetic_code": "not-a-code", "seed": 42})
