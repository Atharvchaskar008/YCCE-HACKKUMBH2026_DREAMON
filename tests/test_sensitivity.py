"""How far does the answer move when an input changes?

A judge asked what happens if an input changes, and a single run cannot say.
These tests pin the four things that make the sweep trustworthy:

* it is OFF by default, because it is many runs and must never happen by
  accident;
* the ranking is right, since the ranking is the entire point - a parameter
  with a genuinely larger effect must rank above one with a smaller effect;
* it is deterministic, like everything else here;
* a parameter that moved nothing is reported with a swing of zero rather than
  dropped, because "we tested it and it did not matter" and "we never tested
  it" are different claims and a reader must be able to tell them apart.
"""
import pytest

import server
from shared.sensitivity import (LIMITATION, summarise, sweep, table,
                                tornado_chart)

SWEPT = ["population", "habitat", "crispr"]


# ------------------------------------------------------------ the mechanism

def _linear(payload):
    """A toy model where 'big' moves the output ten times more than 'small'."""
    return {"metrics": [{"id": "OUT",
                         "value": 10 * payload.get("big", 1) + payload.get("small", 1)}]}


def _get(result, key):
    return next(m["value"] for m in result["metrics"] if m["id"] == key)


def test_the_ranking_puts_the_bigger_lever_first():
    """The ranking is the whole point of the exercise."""
    r = sweep(_linear, {"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "output"}, extract=_get)
    assert [x["parameter"] for x in r["ranking"]] == ["big", "small"]
    assert r["ranking"][0]["largest_swing"] > r["ranking"][1]["largest_swing"]


def test_a_parameter_that_moves_nothing_is_reported_not_dropped():
    def flat(payload):
        return {"metrics": [{"id": "OUT", "value": payload.get("big", 1)}]}

    r = sweep(flat, {"big": 1, "inert": 1},
              params={"big": (0, 2), "inert": (0, 99)},
              outputs={"OUT": "output"}, extract=_get)
    names = [x["parameter"] for x in r["ranking"]]
    assert "inert" in names, "a parameter with no effect was omitted entirely"
    inert = next(x for x in r["ranking"] if x["parameter"] == "inert")
    assert inert["largest_swing"] == 0
    assert "no measurable effect" in inert["note"]


def test_the_run_count_is_one_plus_two_per_parameter():
    r = sweep(_linear, {"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    assert r["runs"] == 5


def test_the_sweep_is_deterministic():
    kw = dict(base_payload={"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    a, b = sweep(_linear, **kw), sweep(_linear, **kw)
    assert a["rows"] == b["rows"] and a["ranking"] == b["ranking"]


def test_an_unmeasurable_output_does_not_read_as_no_effect():
    def broken(payload):
        return {"metrics": [{"id": "OUT", "value": "unknown"}]}

    r = sweep(broken, {"x": 1}, params={"x": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    entry = r["ranking"][0]
    assert entry["largest_swing"] == "unknown"
    assert "could not be measured" in entry["note"]


def test_the_interaction_limitation_travels_with_every_result():
    """One-at-a-time cannot see interactions, and the result must say so."""
    r = sweep(_linear, {"big": 1}, params={"big": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    assert r["limitation"] == LIMITATION
    assert "interaction" in LIMITATION.lower()


def test_the_chart_is_an_ordinary_bar_chart():
    """A tornado chart is a sorted bar chart, so no new rendering code and
    nothing in the interface has to change."""
    r = sweep(_linear, {"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    c = tornado_chart(r["ranking"], "X-C1", "t")
    assert c["kind"] == "bar" and c["id"] == "X-C1"
    assert c["categories"][0] == "big"


def test_the_table_is_ranked_best_first():
    r = sweep(_linear, {"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    t = table(r, "X-T1", "t")
    assert t["rows"][0][1] == "big"


def test_the_summary_names_the_lever():
    r = sweep(_linear, {"big": 1, "small": 1},
              params={"big": (0, 2), "small": (0, 2)},
              outputs={"OUT": "o"}, extract=_get)
    assert "big" in summarise(r)


# -------------------------------------------------------- in the real modules

@pytest.mark.parametrize("fid", SWEPT)
def test_the_flag_is_off_by_default(fid):
    """A sweep is many runs. It must never happen because somebody forgot."""
    body = server.load_feature(fid).run({"seed": 42, "replicates": 4})
    assert body.get("sensitivity") is None, f"{fid} swept without being asked"


@pytest.mark.parametrize("fid", SWEPT)
def test_turning_the_flag_off_leaves_the_result_untouched(fid):
    """The sweep must not perturb the run it is measuring."""
    mod = server.load_feature(fid)
    a = mod.run({"seed": 42, "replicates": 4})
    b = mod.run({"seed": 42, "replicates": 4, "sensitivity": False})
    assert [m["value"] for m in a["metrics"] if not m.get("volatile")] == \
           [m["value"] for m in b["metrics"] if not m.get("volatile")]


@pytest.mark.parametrize("fid", SWEPT)
def test_the_sweep_produces_a_ranking_and_a_limitation(fid):
    body = server.load_feature(fid).run(
        {"seed": 42, "replicates": 4, "sensitivity": True})
    s = body["sensitivity"]
    assert s["ranking"], f"{fid} swept and ranked nothing"
    assert s["runs"] == 1 + 2 * len({r["parameter"] for r in s["ranking"]})
    assert "interaction" in s["limitation"].lower()
    ranks = [r["rank"] for r in s["ranking"]]
    assert ranks == sorted(ranks), "the ranking is not in rank order"


def test_population_reports_the_replicate_cap_it_applied():
    """A quietly reduced replicate count would make every swing look steadier
    than it is."""
    body = server.load_feature("population").run(
        {"seed": 42, "replicates": 20, "sensitivity": True})
    s = body["sensitivity"]
    assert s["replicates_used"] <= s["replicates_requested"]
    assert s["replicates_used"] == 6


def test_crispr_does_not_sweep_past_the_pigeonhole_bound():
    """The seed index is lossless only to blocks-1 mismatches. Sweeping past
    that compares two different search methods, not two parameter values."""
    body = server.load_feature("crispr").run({"seed": 42, "sensitivity": True})
    s = body["sensitivity"]
    highs = [r["parameter_value"] for r in s["rows"]
             if r["parameter"] == "max_mismatches" and r["side"] == "high"]
    assert max(highs) <= 4, "the sweep exceeded the lossless bound"
    assert "lossless" in s.get("range_cap", ""), "the cap was applied but not reported"


def test_crispr_safety_is_robust_to_our_own_tuning_choices():
    """A real finding worth protecting: the two decoy guides are caught at
    every setting swept, so the verdict is a property of the guides rather
    than an artefact of where we drew the line."""
    body = server.load_feature("crispr").run({"seed": 42, "sensitivity": True})
    flagged = [r["result"] for r in body["sensitivity"]["rows"]
               if r["output"] == "CR-M3"]
    assert flagged, "the sweep tracked no high-risk count"
    assert set(flagged) == {2}, (
        f"high-risk count moved across the sweep: {sorted(set(flagged))}. Either "
        "the decoys are no longer reliably caught, or a tuning choice is now "
        "driving the safety verdict.")
