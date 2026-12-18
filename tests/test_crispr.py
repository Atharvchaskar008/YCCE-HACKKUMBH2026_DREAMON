"""CRISPR safety: planted off-target audit, losslessness, validation."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from features.crispr import feature as crispr  # noqa: E402

PLANTED = json.loads((ROOT / "data" / "crispr" / "planted_offtargets.json")
                     .read_text(encoding="utf-8"))


def test_recovers_every_planted_offtarget_coordinate():
    """GATE: 100% of planted off-target sites, at their exact coordinates."""
    for decoy in PLANTED["decoy_guides"]:
        proto = decoy["protospacer"]
        want = [s for s in PLANTED["planted_sites"] if s["guide"] == decoy["name"]]
        r = crispr.run({"seed": 42, "guides": proto, "max_mismatches": 4})
        got = {row[0]: row for row in r["tables"][1]["rows"]}
        for s in want:
            assert s["position"] in got, (
                f"{decoy['name']} planted site at {s['position']} was not found")
            assert got[s["position"]][4] == s["mismatches"], (
                f"wrong mismatch count at {s['position']}")


def test_flags_every_planted_decoy_as_high_risk():
    """GATE: planted high-off-target guides must be explicitly flagged."""
    r = crispr.run({"seed": 42, "max_mismatches": 4})
    rows = {row[0]: row for row in r["tables"][0]["rows"]}
    for decoy in PLANTED["decoy_guides"]:
        assert rows[decoy["protospacer"]][6] == "HIGH", (
            f"{decoy['name']} was not flagged HIGH risk")


def test_high_risk_guides_never_enter_the_multiplex_set():
    r = crispr.run({"seed": 42})
    chosen = {row[0] for row in r["tables"][2]["rows"]}
    for decoy in PLANTED["decoy_guides"]:
        assert decoy["protospacer"] not in chosen


def test_rejection_table_accounts_for_every_high_risk_guide():
    r = crispr.run({"seed": 42})
    flagged = next(m["value"] for m in r["metrics"] if m["id"] == "CR-M3")
    rejected = {row[0] for row in r["tables"][3]["rows"]}
    rejected.discard("none rejected")
    assert len(rejected) >= flagged, "a flagged guide is missing from the rejection table"


def test_seed_index_is_lossless_against_exhaustive():
    """The pigeonhole index must find exactly what the exhaustive scan finds."""
    a = crispr.run({"seed": 42, "scan_mode": "index", "max_mismatches": 4, "seed_blocks": 5})
    b = crispr.run({"seed": 42, "scan_mode": "exhaustive", "max_mismatches": 4})
    ha = {row[0]: (row[4], row[6]) for row in a["tables"][0]["rows"]}
    hb = {row[0]: (row[4], row[6]) for row in b["tables"][0]["rows"]}
    assert ha == hb


def test_mismatch_offsets_are_within_the_guide():
    r = crispr.run({"seed": 42, "guides": PLANTED["decoy_guides"][0]["protospacer"]})
    for row in r["tables"][1]["rows"]:
        if row[5] == "none":
            continue
        for o in str(row[5]).split(","):
            assert 0 <= int(o) <= 19


def test_gate_is_met_with_evidence():
    r = crispr.run({"seed": 42})
    g = next(x for x in r["gates"] if x["id"] == "crispr-off-target-audit")
    assert g["state"] == "met"
    assert "11/11" in g["evidence"]


# ---- negative paths
def test_rejects_short_guide():
    with pytest.raises(ValueError, match="must be exactly 20 nt"):
        crispr.run({"seed": 1, "guides": "ACGT"})


def test_rejects_bad_pam():
    with pytest.raises(ValueError, match="pam must be"):
        crispr.run({"seed": 1, "pam": "XYZ"})


def test_rejects_lossy_index_configuration():
    """Index mode must refuse a mismatch budget it cannot guarantee."""
    with pytest.raises(ValueError, match="lossless only up to"):
        crispr.run({"seed": 1, "scan_mode": "index", "seed_blocks": 2, "max_mismatches": 4})


def test_rejects_bad_seed_blocks():
    with pytest.raises(ValueError, match="seed_blocks must be"):
        crispr.run({"seed": 1, "seed_blocks": 3})
