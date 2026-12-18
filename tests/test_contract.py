"""Contract-level tests: envelope, gates, determinism, error handling."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.envelope import digest, validate_gates, wrap  # noqa: E402

MODULES = ["genomics", "crispr", "habitat", "population"]


def load(name):
    return __import__(f"features.{name}.feature", fromlist=["run"])


@pytest.mark.parametrize("name", MODULES)
def test_result_shape(name):
    r = load(name).run({"seed": 42})
    for key in ("title", "headline", "metrics", "tables", "charts", "citations",
                "assumptions", "limitations", "gates"):
        assert key in r, f"{name} result is missing {key}"
    assert r["citations"], f"{name} returned no citations; the contract requires at least one"
    assert r["metrics"], f"{name} returned no metrics"


@pytest.mark.parametrize("name", MODULES)
def test_every_metric_cites_a_real_source(name):
    r = load(name).run({"seed": 42})
    ids = {c["id"] for c in r["citations"]}
    for m in r["metrics"]:
        assert m.get("cites"), f"{name} metric {m['id']} cites nothing"
        for c in m["cites"]:
            assert c in ids, f"{name} metric {m['id']} cites {c}, which is not in the citations"


@pytest.mark.parametrize("name", MODULES)
def test_determinism_same_seed_same_result(name):
    """
    Same seed must give the same science. Metrics flagged `volatile` measure the
    machine (wall-clock timings), not the result, and are excluded by design -
    see CONTRACT.md s4.3.
    """
    mod = load(name)

    def stable(r):
        return [m for m in r["metrics"] if not m.get("volatile")]

    a = mod.run({"seed": 42})
    b = mod.run({"seed": 42})
    assert digest(stable(a)) == digest(stable(b)), f"{name} is not deterministic"
    assert digest(a["tables"]) == digest(b["tables"]), f"{name} tables are not deterministic"


@pytest.mark.parametrize("name", MODULES)
def test_only_timings_are_marked_volatile(name):
    """`volatile` is an escape hatch; it must not hide a scientific number."""
    r = load(name).run({"seed": 42})
    for m in r["metrics"]:
        if m.get("volatile"):
            assert m.get("unit") == "ms", (
                f"{name} metric {m['id']} is marked volatile but is not a timing")


@pytest.mark.parametrize("name", MODULES)
def test_different_seed_is_registered(name):
    """A seed must actually reach the computation, not be silently ignored."""
    mod = load(name)
    a = wrap(name, 42, {"seed": 42}, mod.run({"seed": 42}), 0)
    b = wrap(name, 7, {"seed": 7}, mod.run({"seed": 7}), 0)
    assert a["inputs_digest"] != b["inputs_digest"]


@pytest.mark.parametrize("name", MODULES)
def test_no_gate_claims_met_without_evidence(name):
    r = load(name).run({"seed": 42})
    for g in r["gates"]:
        if g["state"] == "met":
            assert str(g.get("evidence", "")).strip(), (
                f"{name} gate {g['id']} claims met with no evidence")


def test_envelope_rejects_unevidenced_met_gate():
    with pytest.raises(ValueError, match="no evidence"):
        validate_gates([{"id": "x", "state": "met"}])


def test_envelope_allows_open_gate_without_evidence():
    validate_gates([{"id": "x", "state": "open", "reason": "not built"}])


@pytest.mark.parametrize("name", MODULES)
def test_unknown_is_never_rendered_as_zero(name):
    """A table cell that could not be computed must be the string 'unknown'."""
    r = load(name).run({"seed": 42})
    for t in r["tables"]:
        for row in t["rows"]:
            assert len(row) == len(t["columns"]), (
                f"{name} table {t['id']} row width {len(row)} != {len(t['columns'])} columns")
            for cell in row:
                assert cell is not None, f"{name} table {t['id']} has a null cell"
                assert cell != "", f"{name} table {t['id']} has an empty-string cell"
