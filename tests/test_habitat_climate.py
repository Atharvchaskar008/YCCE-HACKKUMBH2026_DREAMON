import hashlib

import pytest

from features.habitat import climate, feature


def test_worldclim_sample_and_alignment():
    sample = (climate.DATA / "worldclim_bio_central_india.csv").read_bytes()
    assert hashlib.sha256(sample.replace(b"\r\n", b"\n")).hexdigest() == (
        "6361f9a04fb15da7ae8d4c29058d45738f899e53d7c07ef547324ffec911a45e")
    wc, metrics = climate.central_india("worldclim")
    assert len(wc) == 12 and all(len(row) == 16 for row in wc)
    assert (wc[0][0]["temp"], wc[0][0]["precip"]) == (25.71971, 1200)
    assert [m["value"] for m in metrics] == [0.56, 154.83]
    assert "192 matched" in metrics[0]["note"]


def test_climate_source_drives_food_and_habitat_without_lapse_correction():
    wc = feature.run({"climate_source": "worldclim"})
    era = feature.run({"climate_source": "era5"})
    assert wc["handoff"]["food_k_baseline"] != era["handoff"]["food_k_baseline"]
    assert wc["charts"] != era["charts"]
    assert wc == feature.run({"climate_source": "worldclim", "seed": 1, "lapse_c_per_100m": 0})
    for result in (wc, era):
        assert all("synthetic" not in a.lower() for a in result["assumptions"])
        cites = {c["id"] for c in result["citations"]}
        assert all(set(m["cites"]) <= cites for m in result["metrics"])
    with pytest.raises(ValueError, match="climate_source"):
        feature.run({"climate_source": "invalid"})


def test_missing_climate_is_excluded(monkeypatch):
    read = climate._read

    def with_gap(name):
        rows = read(name)
        if name.startswith("worldclim"):
            rows[0, 0]["bio1_c"] = "unknown"
        return rows

    monkeypatch.setattr(climate, "_read", with_gap)
    result = feature.run({"climate_source": "worldclim"})
    metrics = {m["id"]: m for m in result["metrics"]}
    assert "191 matched" in metrics["WC-M1"]["note"]
    assert metrics["HA-M5"]["value"] == 1
    assert all(c["series"][0]["cells"][0][2] is None for c in result["charts"][:2])
