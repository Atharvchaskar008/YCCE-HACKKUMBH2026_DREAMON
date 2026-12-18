"""Integration: the coupled pipeline and the HTTP surface."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from features.habitat import feature as habitat  # noqa: E402
from features.pipeline import feature as pipeline  # noqa: E402

FAST = {"replicates": 8, "generations": 30}


# ---------------------------------------------------------------- coupling
def test_pipeline_runs_all_four_stages():
    r = pipeline.run({"seed": 42, **FAST})
    ledger = next(t for t in r["tables"] if t["id"] == "PL-T1")
    assert [row[1] for row in ledger["rows"]] == ["genomics", "crispr", "habitat", "population"]


def test_pipeline_reports_all_four_gates_met():
    r = pipeline.run({"seed": 42, **FAST})
    states = {g["id"]: g["state"] for g in r["gates"]}
    for gate in ("molecular-comparison", "crispr-off-target-audit",
                 "climate-shock-coupling", "population-genetic-rescue"):
        assert states.get(gate) == "met", f"{gate} is {states.get(gate)}"


def test_handoff_values_actually_travel_between_stages():
    """The population stage must receive the genomics and habitat numbers."""
    r = pipeline.run({"seed": 42, **FAST})
    h = r["handoff"]
    assert h["deleterious_load"] == 12
    assert h["k_warmed"] < h["k_baseline"], "warming must reduce carrying capacity"
    assert 0.0 <= h["thermal_stress"] <= 1.0
    assert h["rescue_efficiency"] != "unknown"


def test_citations_are_namespaced_per_stage():
    r = pipeline.run({"seed": 42, **FAST})
    prefixes = {c["id"].split("/")[0] for c in r["citations"] if "/" in c["id"]}
    assert {"GEN", "CRI", "HAB", "POP"} <= prefixes


def test_larger_shock_reduces_capacity_more():
    a = habitat.run({"seed": 42, "warming_c": 1.0})
    b = habitat.run({"seed": 42, "warming_c": 3.5})
    ka = a["handoff"]["k_warmed"]
    kb = b["handoff"]["k_warmed"]
    assert kb <= ka, f"+3.5C gave K={kb} but +1.0C gave K={ka}"


def test_unknown_cells_are_excluded_not_counted_as_loss():
    r = habitat.run({"seed": 42, "unsurveyed_pct": 25})
    unknown = next(m["value"] for m in r["metrics"] if m["id"] == "HA-M5")
    assert unknown > 0
    note = next(m["note"] for m in r["metrics"] if m["id"] == "HA-M5")
    assert "NOT counted as habitat loss" in note


def test_pipeline_rejects_one_sided_fasta():
    with pytest.raises(ValueError):
        pipeline.run({"seed": 1, "delta_t": 99})


# ------------------------------------------------------------------- HTTP
@pytest.fixture(scope="module")
def server(http_server):
    return http_server


def post(base, path, body):
    req = urllib.request.Request(base + path, method="POST",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=120).read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


def test_all_modules_are_registered(server):
    """The original modules and all three wildlife corridor tools are built."""
    d = json.loads(urllib.request.urlopen(server + "/api/features").read())
    ids = {f["id"] for f in d["features"]}
    assert ids == {"pipeline", "genomics", "crispr", "population", "habitat",
                   "weaklinks", "corridors", "critical_habitat"}
    assert all(f["built"] for f in d["features"])
    # the dashboard opens on the habitat map, which is the demo's first question
    assert d["default_feature"] == "habitat"


def test_dashboard_data_and_crossing_map(server):
    def get(path):
        return json.loads(urllib.request.urlopen(server + path).read())

    assert get("/api/benchmarks") == json.loads((ROOT / "benchmark_results.json").read_text())
    assert "tiger" in get("/data/iucn/status.json")
    run = post(server, "/api/run", {"feature": "critical_habitat", "seed": 42,
                                   "payload": {"demo": "continuous"}})
    assert run["feature"] == "critical_habitat"
    assert get("/api/runs/" + run["run_id"])["metrics"] == run["metrics"]


def test_both_habitat_tools_are_registered_and_labelled(server):
    d = json.loads(urllib.request.urlopen(server + "/api/features").read())
    by_id = {f["id"]: f for f in d["features"]}
    assert by_id["weaklinks"]["label"] == "Find weak links"
    assert by_id["corridors"]["label"] == "Reconnect habitats"
    assert by_id["weaklinks"]["built"] and by_id["corridors"]["built"]


def test_run_is_saved_immutably_and_reproduces(server):
    body = {"feature": "habitat", "seed": 42, "payload": {}}
    a = post(server, "/api/run", body)
    b = post(server, "/api/run", body)
    assert a["inputs_digest"] == b["inputs_digest"]
    assert a["run_id"] != b["run_id"]
    fetched = json.loads(urllib.request.urlopen(server + f"/api/runs/{a['run_id']}").read())
    assert fetched["inputs_digest"] == a["inputs_digest"]


def test_bad_input_returns_contract_error(server):
    r = post(server, "/api/run", {"feature": "population", "seed": 1,
                                  "payload": {"founders": 5, "quasi_extinction": 9}})
    assert r["schema"] == "dreamon.error.v1"
    assert r["code"] == "invalid_input"


def test_unknown_feature_is_rejected(server):
    r = post(server, "/api/run", {"feature": "nope", "payload": {}})
    assert r["code"] == "unknown_feature"


def test_qa_answers_only_from_the_run(server):
    a = post(server, "/api/run", {"feature": "habitat", "seed": 42, "payload": {}})
    r = post(server, "/api/ask", {"run_id": a["run_id"], "question": "how much habitat was lost"})
    assert r["method"] == "local-retrieval"
    assert r["facts"]
    nonsense = post(server, "/api/ask",
                    {"run_id": a["run_id"], "question": "zzzqqq unrelated xyzzy"})
    assert nonsense["facts"] == []


def test_qa_requires_a_real_run(server):
    r = post(server, "/api/ask", {"run_id": "does-not-exist", "question": "x"})
    assert r["code"] == "no_such_run"


def test_source_files_are_not_served(server):
    for path in ("/server.py", "/shared/envelope.py", "/etc/passwd"):
        try:
            urllib.request.urlopen(server + path, timeout=5)
            assert False, f"{path} should not be served"
        except urllib.error.HTTPError as e:
            assert e.code == 404
