import math

import pytest

from features.habitat import feature as habitat
from features.trophic import feature as trophic


def test_miami_limits_and_unknowns():
    assert trophic.miami_npp(0, 8000) == pytest.approx(3000 / (1 + math.exp(1.315)))
    assert trophic.miami_npp(30, 500) == pytest.approx(3000 * (1 - math.exp(-0.332)))
    assert trophic.miami_npp(25, 0) == 0
    assert trophic.miami_npp(None, 500) == trophic.miami_npp(20, "unknown") == "unknown"


def test_area_units_and_transfers():
    cells = [(25, 900, 0.6, 4), (20, None, 1, 5), (25, 1200, 0.3, 4)]
    plants = 4 * trophic.miami_npp(25, 900)
    prey = plants * 0.6 * 0.1
    assert trophic.production(cells, 0.5, 0.1, 1, 2) == pytest.approx(
        (4, plants, prey, prey * 0.1 / 2))
    assert trophic.production(cells[1:2], 0.5, 0.1, 1, 2) == ("unknown",) * 4


def test_amplification_depends_on_scenario():
    payload = {"seed": 42, "warming_c": 1, "precip_change_pct": -8}
    result = trophic.run(payload)
    assert result == trophic.run(payload)
    metrics = {m["id"]: m["value"] for m in result["metrics"]}
    assert metrics["TR-M3"] > metrics["TR-M4"] > 0
    assert metrics["TR-M8"] == pytest.approx(metrics["TR-M3"] / metrics["TR-M4"], abs=0.0001)
    assert trophic.run({"seed": 42})["handoff"]["trophic_amplification"] < 1
    assert all(set(m["cites"]) <= {c["id"] for c in result["citations"]}
               for m in result["metrics"])


def test_no_shock_or_no_habitat():
    h = habitat.run({"warming_c": 0, "precip_change_pct": 0})["handoff"]
    assert h["k_baseline"] == h["k_warmed"]
    assert h["trophic_amplification"] == "unknown"
    barren = habitat.run({"base_precip_mm": 0})["handoff"]
    assert barren["k_baseline"] == barren["k_warmed"] == 0
    assert barren["trophic_amplification"] == "unknown"


def test_food_reaches_population_handoff_and_space_still_limits():
    h = habitat.run({"seed": 42})["handoff"]
    half = habitat.run({"seed": 42, "transfer_efficiency": 0.05})["handoff"]
    for state in ("baseline", "warmed"):
        food = h["food_k_" + state]
        assert half["food_k_" + state] == pytest.approx(food / 4)
        assert h["k_" + state] == round(food * h["connectivity_" + state])
        assert half["k_" + state] < h["k_" + state]
    assert habitat.run({"seed": 42, "predator_share": 1})["handoff"]["k_baseline"] == 118


@pytest.mark.parametrize("param,val", [("transfer_efficiency", 1.1), ("predator_share", -1),
                                      ("predator_need_t_year", 0)])
def test_invalid_inputs(param, val):
    with pytest.raises(ValueError, match=param):
        trophic.run({param: val})
