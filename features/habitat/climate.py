"""Paired Central India climate inputs, read offline by grid ID and coordinates."""
import csv
import math
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[2] / "real_data" / "habitat"
SOURCES = {"era5": "ERA5 2023", "worldclim": "WorldClim 2.1 (1970–2000)"}


def _read(filename):
    cells = {}
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            key = int(row["row"]), int(row["col"])
            if key in cells:
                raise ValueError(f"Duplicate climate cell {key}")
            cells[key] = row
    if set(cells) != {(r, c) for r in range(12) for c in range(16)}:
        raise ValueError("Expected a complete 12 x 16 Central India grid")
    return cells


def _number(value):
    if value in ("", "unknown", None):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def central_india(source):
    era = _read("central_india_tiger_climate_elev.csv")
    wc = _read("worldclim_bio_central_india.csv")
    terrain = [[] for _ in range(12)]
    paired = []
    for key in sorted(era):
        a, b = era[key], wc[key]
        if any(float(a[k]) != float(b[k]) for k in ("lat", "lon")):
            raise ValueError(f"Climate coordinates differ at {key}")
        et, ep = _number(a["era5_temp_2023_c"]), _number(a["era5_precip_2023_mm"])
        wt, wp = _number(b["bio1_c"]), _number(b["bio12_mm"])
        if None not in (et, ep, wt, wp):
            paired.append((abs(et - wt), abs(ep - wp)))
        temp, rain = (wt, wp) if source == "worldclim" else (et, ep)
        terrain[key[0]].append({"temp": temp, "precip": rain, "elev": _number(a["elev_m"]),
                                "surveyed": None not in (temp, rain)})
    metrics = [
        {"id": f"WC-M{i+1}", "label": f"WorldClim vs ERA5 mean absolute {name} difference",
         "unit": unit, "kind": "index", "cites": ["WC-S1", "WC-S2"],
         "value": round(mean(pair[i] for pair in paired), 3) if paired else "unknown",
         "note": f"{len(paired)} matched cells, 1970–2000 normals vs 2023"}
        for i, (name, unit) in enumerate([("temperature", "°C"), ("rainfall", "mm/year")])
    ]
    return terrain, metrics


CITATIONS = [
    {"id": "WC-S1", "kind": "record", "label": SOURCES["worldclim"],
     "value": "BIO1 and BIO12, 10 arc minutes, Central India",
     "detail": "https://www.worldclim.org/data/worldclim21.html"},
    {"id": "WC-S2", "kind": "record", "label": SOURCES["era5"],
     "value": "Open-Meteo annual temperature and precipitation, Central India",
     "detail": "real_data/habitat/central_india_tiger_climate_elev.csv"},
]
