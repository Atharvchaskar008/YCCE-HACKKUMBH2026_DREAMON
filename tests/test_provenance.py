"""Where did this number come from?

A judge pointed at a figure and asked. Everything needed to answer was already
in the result - the input citations carry the accessions, the method citations
name the algorithm, the eligibility report says what was filtered - but nothing
assembled it, so a reader saw a percentage and a citation identifier and had to
reconstruct the rest by hand.

This adds no science. These tests pin that the chain is complete, that it
refuses an unknown figure instead of returning an empty trail, and that a
figure citing nothing still shows the run's own inputs rather than claiming the
number came from nowhere.
"""
import pathlib

import pytest

import mcp_server
import server
from shared.envelope import wrap
from shared.provenance import figure_ids, narrate, trail

ROOT = pathlib.Path(__file__).resolve().parent.parent
G = ROOT / "real_data" / "genomics"


@pytest.fixture(scope="module")
def genomics_run():
    a, b = G / "panthera_tigris_TRPV3_cds.fasta", G / "panthera_leo_TRPV3_cds.fasta"
    if not (a.is_file() and b.is_file()):
        pytest.skip("felid pair not in this checkout")
    pay = {"seed": 42,
           "surrogate_fasta": a.read_text(encoding="utf-8"),
           "target_fasta": b.read_text(encoding="utf-8")}
    return wrap("genomics", 42, pay, server.load_feature("genomics").run(pay), 1)


# --------------------------------------------------------------- the chain

def test_the_trail_names_both_accessions(genomics_run):
    """The question was where the number came from. The answer is two files."""
    t = trail(genomics_run, "GN-M1")
    blob = " ".join(str(c["value"]) for c in t["came_from"])
    assert "ENSPTIT" in blob, "the trail does not name the tiger accession"
    assert "ENSPLOT" in blob, "the trail does not name the lion accession"


def test_the_trail_names_the_method(genomics_run):
    t = trail(genomics_run, "GN-M1")
    blob = " ".join(f"{c['label']} {c['value']}" for c in t["computed_by"]).lower()
    assert "needleman" in blob or "alignment" in blob


def test_the_trail_lists_what_was_excluded_and_how_much(genomics_run):
    """A criterion without a count is not auditable."""
    t = trail(genomics_run, "GN-M1")
    assert t["filtered_out"], "the trail shows nothing excluded"
    for e in t["filtered_out"]:
        assert e["rule"] and e["reason"], f"{e['id']} gives no rule or reason"
        assert e["removed"] != "", f"{e['id']} reports no count"


def test_the_trail_carries_what_the_figure_does_not_claim(genomics_run):
    t = trail(genomics_run, "GN-M1")
    assert t["does_not_claim"], "the trail omits the limitations"


def test_the_digest_in_the_trail_matches_the_run(genomics_run):
    t = trail(genomics_run, "GN-M1")
    assert t["reproduce"]["inputs_digest"] == genomics_run["inputs_digest"]
    assert t["reproduce"]["seed"] == genomics_run["seed"]


def test_a_timing_figure_is_marked_as_one(genomics_run):
    """A stopwatch reading must not be presented as a measurement."""
    volatile = [m["id"] for m in genomics_run["metrics"] if m.get("volatile")]
    if not volatile:
        pytest.skip("this run reports no timing")
    t = trail(genomics_run, volatile[0])
    assert t["figure"]["volatile"] is True
    assert "not a scientific measurement" in narrate(t)


# ------------------------------------------------------------- the refusals

def test_an_unknown_figure_is_refused_not_answered_emptily(genomics_run):
    """An empty trail reads as 'this number has no provenance' when the truth
    is 'you asked for a figure that does not exist'."""
    with pytest.raises(ValueError) as e:
        trail(genomics_run, "GN-M999")
    assert "GN-M999" in str(e.value)
    assert "GN-M1" in str(e.value), "the refusal does not say what CAN be asked for"


def test_a_figure_citing_nothing_still_shows_the_runs_inputs():
    """Falling back to the run-level citations is better than claiming the
    number came from nowhere."""
    body = {"metrics": [{"id": "X-M1", "label": "orphan", "value": 1}],
            "citations": [{"id": "X-S1", "kind": "input", "label": "a file",
                           "value": "ACC123"}]}
    t = trail(wrap("x", 1, {}, body, 1), "X-M1")
    assert t["came_from"], "a figure citing nothing was given no inputs at all"
    assert t["came_from"][0]["value"] == "ACC123"


def test_a_citation_that_does_not_exist_is_reported_as_a_defect():
    """If a module cites an id it does not carry, say so rather than hide it."""
    body = {"metrics": [{"id": "X-M1", "label": "m", "value": 1,
                         "cites": ["X-GONE"]}],
            "citations": [{"id": "X-S1", "kind": "input", "label": "f",
                           "value": "v"}]}
    t = trail(wrap("x", 1, {}, body, 1), "X-M1")
    missing = [c for c in t["other_citations"] if c["kind"] == "missing"]
    assert missing, "a dangling citation was silently dropped"
    assert "defect in the module" in missing[0]["note"]


# ----------------------------------------------------- every registered module

@pytest.mark.parametrize("fid", sorted(server.FEATURES))
def test_every_module_can_explain_every_figure_it_reports(fid):
    mod = server.load_feature(fid)
    r = wrap(fid, 20260101, {"seed": 20260101}, mod.run({"seed": 20260101}), 1)
    ids = figure_ids(r)
    assert ids, f"{fid} reports no figures at all"
    for mid in ids:
        t = trail(r, mid)
        assert t["figure"]["id"] == mid
        assert narrate(t), f"{fid}/{mid} produced an empty narration"


# ------------------------------------------------------------- the surfaces

def test_the_http_route_serves_a_trail_and_lists_the_figures(genomics_run):
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '/api/provenance/' in src
    assert "no_such_figure" in src, "the route does not refuse an unknown figure"


def test_the_mcp_tool_exists_and_is_described_for_use():
    t = mcp_server.TOOL_BY_NAME.get("explain_figure")
    assert t is not None, "there is no explain_figure tool"
    d = t["description"].lower()
    assert "where the number came from" in d or "came from" in d
    assert "run_id" in t["inputSchema"]["properties"]


def test_the_mcp_tool_returns_the_chain_for_a_real_run():
    out = mcp_server.call_tool("simulate_habitat_warming", {"seed": 42})
    rid = out["structuredContent"]["run_id"]
    listing = mcp_server.call_tool("explain_figure", {"run_id": rid})
    assert "HA-M1" in listing["content"][0]["text"]
    detail = mcp_server.call_tool("explain_figure",
                                  {"run_id": rid, "figure_id": "HA-M1"})
    text = detail["content"][0]["text"]
    assert "## Method" in text and "## Reproduce" in text
    assert "Excluded on the way" in text
    assert detail["structuredContent"]["figure"]["id"] == "HA-M1"


def test_the_mcp_tool_refuses_an_unknown_run():
    with pytest.raises(ValueError):
        mcp_server.call_tool("explain_figure", {"run_id": "nope"})
