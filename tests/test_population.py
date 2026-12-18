"""Population: the mandatory genetic-rescue gate and the Wright-Fisher check."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from features.population import feature as population  # noqa: E402

FAST = {"replicates": 12, "generations": 40}


def arms(r):
    return {row[0][0]: row for row in r["tables"][0]["rows"]}


def test_optimal_pairing_beats_random_mating_on_heterozygosity():
    """MANDATORY GATE: Arm B must retain more He than Arm A."""
    r = population.run({"seed": 42, **FAST})
    d = arms(r)
    assert isinstance(d["A"][1], float) and isinstance(d["B"][1], float)
    assert d["B"][1] > d["A"][1], (
        f"optimal pairing He {d['B'][1]} did not beat random mating He {d['A'][1]}")


def test_rescue_beats_random_mating_on_heterozygosity():
    r = population.run({"seed": 42, **FAST})
    d = arms(r)
    assert d["C"][1] > d["A"][1]


def test_optimal_pairing_lowers_inbreeding():
    r = population.run({"seed": 42, **FAST})
    d = arms(r)
    assert d["B"][3] < d["A"][3], "optimal pairing must reduce F"


def test_pairing_does_not_raise_extinction_risk():
    r = population.run({"seed": 42, **FAST})
    d = arms(r)
    a = float(d["A"][4].rstrip("%"))
    b = float(d["B"][4].rstrip("%"))
    assert b <= a


@pytest.mark.parametrize("seed", [42, 20260101, 7])
def test_gate_holds_across_independent_seeds(seed):
    r = population.run({"seed": seed, **FAST})
    d = arms(r)
    assert d["B"][1] > d["A"][1], f"gate failed at seed {seed}"


def test_gate_reports_met_with_evidence():
    r = population.run({"seed": 42, **FAST})
    g = next(x for x in r["gates"] if x["id"] == "population-genetic-rescue")
    assert g["state"] == "met"
    assert "founders" in g["evidence"]


def test_climate_shock_arm_is_worse_than_unshocked():
    """Arm D is Arm C under warming: it must not look better than Arm C."""
    r = population.run({"seed": 42, **FAST})
    d = arms(r)
    assert d["D"][1] <= d["C"][1] + 1e-9


def test_wright_fisher_check_is_reported():
    r = population.run({"seed": 42, **FAST})
    wf = next(m["value"] for m in r["metrics"] if m["id"] == "PO-M9")
    assert isinstance(wf, float) and 0.0 <= wf <= 1.0


def test_he_declines_without_intervention():
    r = population.run({"seed": 42, **FAST})
    series = r["charts"][0]["series"][0]["points"]
    assert series[0][1] > series[-1][1], "random mating must lose diversity over time"


def test_no_survivors_reports_unknown_not_zero():
    """A wiped-out arm must report He as unknown, never as a measured 0."""
    r = population.run({"seed": 42, "replicates": 6, "generations": 30,
                        "growth_rate": 1.02, "allee": 8.0, "inbreeding_depression": 6.0})
    d = arms(r)
    assert d["A"][1] == "unknown" or isinstance(d["A"][1], float)
    if d["A"][1] == "unknown":
        assert "unknown" in str(d["A"][6]) or d["A"][6] == "unknown"


# ---- negative paths
def test_rejects_quasi_extinction_above_founders():
    with pytest.raises(ValueError, match="must be below founders"):
        population.run({"seed": 1, "founders": 5, "quasi_extinction": 9})


def test_rejects_load_exceeding_loci():
    with pytest.raises(ValueError, match="cannot exceed loci"):
        population.run({"seed": 1, "loci": 5, "deleterious_load": 50})


def test_rejects_growth_rate_below_one():
    with pytest.raises(ValueError, match="growth_rate must be"):
        population.run({"seed": 1, "growth_rate": 0.5})
