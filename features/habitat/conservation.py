"""Offline Red List context, deliberately separate from habitat scoring."""
import json
from pathlib import Path

STATUS = Path(__file__).resolve().parents[2] / "data" / "iucn" / "status.json"


def add_context(result, species_id):
    if not species_id:
        return
    records = json.loads(STATUS.read_text(encoding="utf-8"))
    if not isinstance(species_id, str) or species_id not in records:
        result["limitations"].append("IUCN status unknown for the requested species.")
        return

    record = records[species_id]
    name = record["scientific_name"]
    category = record["category"]
    trend = record["population_trend"]
    year = record["assessment_year"]
    trend_year = record.get("trend_year", year)
    dated = f"assessed {year}" if year != "unknown" else "assessment year unknown"
    label = f"{name}, {dated}, published {record['publication_year']}"
    threats = ", ".join(record["threats"])
    result["citations"].append({
        "id": "RL-S1", "kind": "record", "label": f"IUCN Red List, {label}",
        "value": record["assessment_id"],
        "detail": " ".join(record[key] for key in ("source", "trend_source", "additional_source",
                                                   "later_record") if key in record),
    })
    result["metrics"].append({
        "id": "RL-M1", "label": f"IUCN Red List — {name}", "kind": "index",
        "value": category, "unit": "", "cites": ["RL-S1"],
        "note": f"{dated}, published {record['publication_year']}. Trend ({trend_year}) {trend}.",
    })
    if category == "Extinct":
        warning = "Extinct. No living population can be inferred from this simulation."
    elif trend == "Decreasing":
        warning = (f"High concern. The {trend_year} assessment recorded a decreasing global "
                   "trend. Verify local counts and threats before considering reintroduction.")
    else:
        warning = "Check current local surveys before using the scenario."
    result["limitations"].insert(0, f"{label}. {warning} Documented threats include {threats}. "
                                 "The species selection provides context only. The model is "
                                 "uncalibrated for this species.")
