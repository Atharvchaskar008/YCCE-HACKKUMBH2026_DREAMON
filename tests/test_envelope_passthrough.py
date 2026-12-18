"""The envelope must carry what a module computed, and nothing it did not.

wrap() used to copy a fixed list of keys and silently drop everything else, so
a module could compute a result, return it, and have it thrown away between the
engine and the screen with nothing anywhere to show that it had happened. Two
things were being lost that way:

  eligibility - the report of what a run excluded and why, which is the whole
                answer to the jury's question about inclusion and exclusion
                criteria. Eight modules were computing it and no reader ever
                saw one.
  handoff     - what one stage of the coupled pipeline passes to the next,
                which is the project's central claim about coupling.

These tests pin the passthrough, and pin the two things it must NOT do: change
a fingerprint, or invent a key on a run that has neither.
"""
from pathlib import Path

import pytest

import server
from shared.envelope import digest, wrap

ROOT = Path(__file__).resolve().parent.parent

CONTRACT_KEYS = {
    "schema", "run_id", "feature", "seed", "started_utc", "duration_ms",
    "inputs_digest", "engine", "title", "headline", "metrics", "tables",
    "charts", "citations", "assumptions", "limitations", "gates",
}


def _wrap(body, payload=None, feature="x", seed=1):
    return wrap(feature, seed, payload or {}, body, 1)


MINIMAL = {"citations": [{"id": "A", "kind": "input", "label": "l", "value": "v"}]}


# ------------------------------------------------------------- passthrough

def test_eligibility_and_handoff_are_carried_when_a_module_sets_them():
    r = _wrap(dict(MINIMAL, eligibility={"included": [1], "excluded": []},
                   handoff={"candidate_loci": [7]}))
    assert r["eligibility"] == {"included": [1], "excluded": []}
    assert r["handoff"] == {"candidate_loci": [7]}


def test_a_run_with_neither_does_not_grow_empty_keys():
    """The 74 saved analyses predate this change and must keep their shape."""
    r = _wrap(dict(MINIMAL))
    assert "eligibility" not in r
    assert "handoff" not in r


@pytest.mark.parametrize("empty", [{}, [], None, "", 0])
def test_an_empty_value_is_not_carried(empty):
    r = _wrap(dict(MINIMAL, eligibility=empty, handoff=empty))
    assert "eligibility" not in r and "handoff" not in r


def test_the_contract_keys_are_all_still_present():
    assert CONTRACT_KEYS <= set(_wrap(dict(MINIMAL)))


def test_nothing_else_leaks_through():
    """Passthrough is for two named keys, not an open door."""
    r = _wrap(dict(MINIMAL, secret="x", debug_dump=[1, 2], notes="y"))
    assert set(r) - CONTRACT_KEYS - {"eligibility", "handoff"} == set()


# ------------------------------------------------- the fingerprint is untouched

def test_adding_an_output_key_cannot_change_inputs_digest():
    """inputs_digest is computed over {feature, seed, payload} - the INPUTS -
    so an output key must not move it, or every stored run is invalidated."""
    payload = {"a": 1, "seed": 9}
    bare = _wrap(dict(MINIMAL), payload, seed=9)
    rich = _wrap(dict(MINIMAL, eligibility={"included": [1]},
                      handoff={"x": 2}), payload, seed=9)
    assert bare["inputs_digest"] == rich["inputs_digest"]
    assert bare["inputs_digest"] == digest({"feature": "x", "seed": 9,
                                            "payload": payload})


# ------------------------------------------------------- real modules, end to end

REGISTERED = sorted(server.FEATURES)


@pytest.mark.parametrize("fid", REGISTERED)
def test_every_registered_module_reports_its_eligibility(fid):
    """Eight modules compute this. A reader must be able to see all eight."""
    mod = server.load_feature(fid)
    r = wrap(fid, 20260101, {"seed": 20260101}, mod.run({"seed": 20260101}), 1)
    assert "eligibility" in r, f"{fid} does not report what it included or excluded"
    e = r["eligibility"]
    assert e.get("included") or e.get("excluded"), f"{fid} declared no criteria"


@pytest.mark.parametrize("fid", REGISTERED)
def test_every_criterion_gives_its_scientific_reason(fid):
    """A rule without a reason is a filter nobody can argue with."""
    mod = server.load_feature(fid)
    r = wrap(fid, 20260101, {"seed": 20260101}, mod.run({"seed": 20260101}), 1)
    e = r["eligibility"]
    for entry in list(e.get("included", [])) + list(e.get("excluded", [])):
        assert str(entry.get("reason", "")).strip(), (
            f"{fid}/{entry.get('id')} states a rule with no reason")


def test_the_genomics_exclusion_count_reconciles_with_its_own_metric():
    """The count must agree with the figure already reported, or one is wrong."""
    G = ROOT / "real_data" / "genomics"
    a, b = G / "panthera_tigris_TRPV3_cds.fasta", G / "panthera_leo_TRPV3_cds.fasta"
    if not (a.is_file() and b.is_file()):
        pytest.skip("felid pair not in this checkout")
    mod = server.load_feature("genomics")
    pay = {"surrogate_fasta": a.read_text(encoding="utf-8"),
           "target_fasta": b.read_text(encoding="utf-8"), "seed": 42}
    r = wrap("genomics", 42, pay, mod.run(pay), 1)
    syn = next(m["value"] for m in r["metrics"] if m["id"] == "GN-M6")
    rule = next((x for x in r["eligibility"]["excluded"]
                 if "synonymous" in x.get("rule", "").lower()), None)
    assert rule is not None, "synonymous changes are filtered but not declared"
    assert rule["removed"] == syn, (
        f"eligibility says {rule['removed']} synonymous codons, GN-M6 says {syn}")


def test_the_pipeline_hands_something_to_the_next_stage():
    """The coupling is the project's central claim; it has to be visible."""
    mod = server.load_feature("pipeline")
    r = wrap("pipeline", 42, {"seed": 42}, mod.run({"seed": 42}), 1)
    assert r.get("handoff"), "the coupled pipeline reports no handoff at all"
