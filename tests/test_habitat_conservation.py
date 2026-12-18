import json

import pytest

from features.habitat import conservation, feature
from features.trophic import feature as trophic


def test_red_list_snapshot_and_sources():
    records = json.loads(conservation.STATUS.read_text(encoding="utf-8"))
    assert set(records) == {"tiger", "northern-white-rhino", "vaquita",
                            "great-indian-bustard", "thylacine-demo"}
    for record in records.values():
        assert record["assessment_id"] in record["source"]
        assert record["threats"] and record["category"] and record["population_trend"]
        if record["assessment_year"] != "unknown":
            assert record["assessment_year"] <= record["publication_year"]


@pytest.mark.parametrize("species,year", [("vaquita", 2022), ("great-indian-bustard", 2018),
                                          ("northern-white-rhino", 2008), ("tiger", 2021)])
def test_dated_warning_without_affecting_capacity(species, year):
    result = feature.run({"species_id": species})
    assert result["handoff"] == feature.run({})["handoff"]
    warning = next(s for s in result["limitations"] if "High concern" in s)
    assert str(year) in warning and "decreasing" in warning
    assert any(c["id"] == "RL-S1" for c in result["citations"])
    if species == "northern-white-rhino":
        assert "assessment year unknown, published 2020" in warning


def test_default_species_and_missing_assessments():
    result = trophic.run({"climate_source": "worldclim"})
    assert "Panthera tigris, assessed 2021, published 2022" in result["limitations"][0]
    assert "Extinct" in trophic.run({"species_id": "thylacine-demo"})["limitations"][0]
    assert not any(m["id"] == "RL-M1" for m in feature.run({})["metrics"])
    missing = feature.run({"species_id": "unlisted"})
    assert any("IUCN status unknown" in s for s in missing["limitations"])
