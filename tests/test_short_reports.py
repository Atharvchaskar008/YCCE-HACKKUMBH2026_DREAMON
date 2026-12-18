import pytest

from shared.narrate import deterministic_briefing, short_report


@pytest.mark.parametrize("feature,values,expected", [
    ("habitat", {"HA-M1": 2480, "HA-M2": 2808, "HA-M3": 328}, "increased by 328 km²"),
    ("habitat", {"HA-M1": 30, "HA-M2": 25, "HA-M3": -5}, "decreased by 5 km²"),
    ("habitat", {"HA-M1": 30, "HA-M2": 30, "HA-M3": 0}, "stayed at 30"),
    ("genomics", {"GN-M1": 98.386, "GN-M2": 38}, "98.386%"),
    ("critical_habitat", {"CH-M2": 0, "CH-M3": 1}, "one connected area"),
    ("corridors", {"CO-M1": 3, "CO-M5": 5, "CO-M6": 2}, "from 5 to 2"),
    ("weaklinks", {"WL-M1": 12, "WL-M3": 7, "WL-M4": 8}, "from 7 to 8"),
    ("population", {"PO-M1": 0.8, "PO-M2": 0.6}, "Random pairing preserved more"),
    ("population", {"PO-M1": 0, "PO-M2": 0}, "same genetic diversity"),
    ("pipeline", {"PL-M6": 70, "PL-M7": 20}, "20% with planned pairing"),
    ("crispr", {"CR-M2": 5, "CR-M3": 0}, "cannot establish safety"),
    ("population", {"PO-M1": "unknown"}, "too little information"),
])
def test_brief_reports(feature, values, expected):
    result = {"feature": feature, "metrics": [{"id": k, "value": v} for k, v in values.items()]}
    report = short_report(result)
    assert expected in report
    assert len(report.split()) <= 45
    assert deterministic_briefing(result)["briefing"] == [report]


def test_food_report_uses_capacity_and_carbon():
    result = {"feature": "habitat", "title": "Food Chain & Carbon", "metrics": [
        {"id": f"HA-M{i}", "value": v} for i, v in [(8, 75), (9, 63), (14, 17.595), (15, 15.114)]
    ]}
    report = short_report(result)
    assert "75 animals" in report and "63 afterward" in report
    assert "15.114 million tonnes" in report
