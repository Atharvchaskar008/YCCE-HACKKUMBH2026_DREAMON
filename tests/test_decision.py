"""A result must say whether its numbers are acceptable, and cite who decided.

A judge asked how anyone is supposed to know whether a result is a good
outcome or a bad one. We reported numbers and never said what counted as
acceptable, which is the difference between a calculator and decision support.

These tests pin the two things that make a threshold trustworthy: it names a
published source, and an unmeasured value never resolves to a pass. They also
pin the thing that caught a real defect while this was being written - judging
only the guides that survived an audit reads as "nothing was wrong" on a run
where dangerous guides were found and dropped.
"""
import pathlib

import pytest

import server
from shared.decision import (ACCEPTABLE, FAILS, MARGIN, MARGINAL, THRESHOLDS,
                             UNKNOWN, citation, summarise, verdict)

ROOT = pathlib.Path(__file__).resolve().parent.parent


# ------------------------------------------------- the thresholds themselves

@pytest.mark.parametrize("key", sorted(THRESHOLDS))
def test_every_threshold_names_a_source_and_a_reason(key):
    """A threshold a reader cannot attribute is no better than one we invented."""
    t = THRESHOLDS[key]
    assert str(t.get("source", "")).strip(), f"{key} cites nobody"
    assert len(str(t.get("why", "")).strip()) > 40, f"{key} does not say why the line is there"
    assert t["op"] in (">=", "<")
    assert isinstance(t["value"], (int, float))


def test_the_published_figures_are_the_published_figures():
    """These are quoted in the pitch, so a silent edit would make us wrong."""
    assert THRESHOLDS["ne_short_term"]["value"] == 50
    assert THRESHOLDS["ne_long_term"]["value"] == 500
    assert THRESHOLDS["inbreeding_f"]["value"] == 0.125
    assert THRESHOLDS["he_retention"]["value"] == 0.90


def test_an_unknown_threshold_is_refused():
    with pytest.raises(ValueError):
        verdict("not_a_threshold", 1)


# ------------------------------------------------------------- the verdicts

@pytest.mark.parametrize("measured", ["unknown", None, "", "n/a", True, False])
def test_an_unmeasured_value_never_passes(measured):
    """The rule the whole project rests on: unknown is not a good result."""
    for key in THRESHOLDS:
        v = verdict(key, measured)
        assert v["verdict"] == UNKNOWN, (
            f"{key} returned {v['verdict']} for {measured!r}")
        assert v["verdict"] not in (ACCEPTABLE, MARGINAL)
        assert "never counted as a pass" in v.get("note", "")


def test_a_clear_pass_and_a_clear_failure():
    assert verdict("ne_short_term", 120)["verdict"] == ACCEPTABLE
    assert verdict("ne_short_term", 5)["verdict"] == FAILS
    assert verdict("inbreeding_f", 0.01)["verdict"] == ACCEPTABLE
    assert verdict("inbreeding_f", 0.40)["verdict"] == FAILS


def test_marginal_fires_inside_the_band_and_not_outside_it():
    """A population at Ne 47 has not met the criterion, but reporting it flatly
    next to one at Ne 5 would hide the difference that matters."""
    limit = THRESHOLDS["ne_short_term"]["value"]
    just_inside = limit * (1 - MARGIN) + 0.5
    just_outside = limit * (1 - MARGIN) - 0.5
    assert verdict("ne_short_term", just_inside)["verdict"] == MARGINAL
    assert verdict("ne_short_term", just_outside)["verdict"] == FAILS

    f_limit = THRESHOLDS["inbreeding_f"]["value"]
    assert verdict("inbreeding_f", f_limit * (1 + MARGIN) - 0.001)["verdict"] == MARGINAL
    assert verdict("inbreeding_f", f_limit * (1 + MARGIN) + 0.01)["verdict"] == FAILS


def test_the_boundary_itself_passes():
    assert verdict("ne_short_term", 50)["verdict"] == ACCEPTABLE
    assert verdict("inbreeding_f", 0.125)["verdict"] != ACCEPTABLE   # strict <


def test_a_verdict_carries_everything_needed_to_argue_with_it():
    v = verdict("he_retention", 0.72)
    for key in ("measured", "threshold", "op", "source", "why", "margin", "label"):
        assert v[key] not in (None, ""), f"verdict is missing {key}"


def test_the_summary_leads_with_the_failures():
    line = summarise([verdict("ne_short_term", 120), verdict("inbreeding_f", 0.4)])
    assert "not met" in line and "inbreeding" in line.lower()
    clean = summarise([verdict("ne_short_term", 120), verdict("inbreeding_f", 0.01)])
    assert "All" in clean and "met" in clean


def test_the_threshold_citation_is_traceable():
    c = citation("ne_short_term", "PO-D1")
    assert c["id"] == "PO-D1"
    assert "Franklin" in c["note"]
    assert "50" in c["value"]


# --------------------------------------------------------- in the real modules

def test_population_judges_the_rescue_plan_against_published_criteria():
    mod = server.load_feature("population")
    body = mod.run({"seed": 42, "replicates": 6})
    vs = body.get("verdicts")
    assert vs, "population reports no verdicts"
    keys = {v["key"] for v in vs}
    assert {"ne_short_term", "ne_long_term", "inbreeding_f", "he_retention"} <= keys
    for v in vs:
        assert v["verdict"] in (ACCEPTABLE, MARGINAL, FAILS, UNKNOWN)
        assert str(v.get("arm", "")).strip(), "a verdict does not say which arm it judges"


def test_population_shows_the_baseline_beside_the_plan():
    """Without the do-nothing arm next to it, a verdict has nothing to mean."""
    mod = server.load_feature("population")
    body = mod.run({"seed": 42, "replicates": 6})
    arms = {v.get("arm", "") for v in body["verdicts"]}
    assert any("Arm C" in a for a in arms) and any("Arm A" in a for a in arms)


def test_population_verdict_matches_the_metric_it_came_from():
    """If the verdict and the metric ever disagree, one of them is wrong."""
    mod = server.load_feature("population")
    body = mod.run({"seed": 42, "replicates": 6})
    f_metric = next(m["value"] for m in body["metrics"] if m["id"] == "PO-M8")
    f_verdict = next(v for v in body["verdicts"]
                     if v["key"] == "inbreeding_f" and "Arm C" in v.get("arm", ""))
    assert f_verdict["measured"] == f_metric


def test_crispr_judges_the_nearest_off_target_not_an_average():
    """An aggregate discounts mismatches far from the PAM, which is where the
    planted decoys hid theirs. The nearest-match distance cannot be averaged
    away, so that is what the criterion uses."""
    mod = server.load_feature("crispr")
    body = mod.run({"seed": 42})
    keys = {v["key"] for v in body["verdicts"]}
    assert "guide_min_mismatch" in keys


def test_crispr_says_what_the_audit_rejected():
    """The defect this test exists for.

    The chosen set is what SURVIVED the audit. Judging only that reads as
    "nothing was wrong" on the synthetic genome, where two decoy guides are
    caught and dropped - a reader would never learn they existed.
    """
    mod = server.load_feature("crispr")
    body = mod.run({"seed": 42})                      # planted decoys
    high = next(m["value"] for m in body["metrics"] if m["id"] == "CR-M3")
    assert high == 2, "the planted decoys are no longer being caught"
    line = body["verdict_summary"]
    assert "rejected 2" in line, (
        "the verdict does not mention the guides the audit removed, so it reads "
        "as though nothing was wrong")


def test_crispr_says_so_when_nothing_was_rejected():
    locus = ROOT / "real_data" / "crispr" / "felis_catus_TRPV3_locus.fasta"
    if not locus.is_file():
        pytest.skip("real locus not in this checkout")
    mod = server.load_feature("crispr")
    body = mod.run({"seed": 42, "genome_fasta": locus.read_text(encoding="utf-8")})
    assert "No candidate was rejected" in body["verdict_summary"]
