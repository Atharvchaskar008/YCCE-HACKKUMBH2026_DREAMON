"""Offline regression checks for provenance, projection and fallback."""
import json
from pathlib import Path

import pytest

from features.constraint import track
from features.genomics.feature import run
from shared.bio import parse_fasta

GENOMICS = Path(__file__).resolve().parents[1] / "real_data/genomics"


def fasta(name):
    return (GENOMICS / f"{name}_cds.fasta").read_text(encoding="utf-8")


def sequence(name):
    return parse_fasta(fasta(name))[0][1]


def test_reference_cache_coverage():
    cache = json.loads(track.CACHE.read_text(encoding="utf-8"))
    for gene, length, access, files in [("TRPV3", 2373, "NM_145068.4", 3),
                                        ("MC1R", 954, "NM_002386.4", 2)]:
        ref = cache[gene]
        assert ref["transcript"] == access
        assert sum(len(block) for block in ref["scores"].values()) == length
        assert len(ref["projections"]) == files
        for item in ref["projections"].values():
            seq = parse_fasta((GENOMICS / item["file"]).read_text(encoding="utf-8"))[0][1]
            mapped, detail = track._project(seq, cache)
            assert access in detail and len(mapped) == sum(j-i for i, j, _ in item["blocks"])
            assert min(mapped) >= 0 and max(mapped) < len(seq) // 3


@pytest.mark.parametrize("name,coords,values", [
    ("panthera_leo_TRPV3", "chr17:3554849,3554848,3554847", (4.721, 6.309, 8.866)),
    ("elephas_maximus_MC1R", "chr16:89919258,89919259,89919260", (2.81, 1.747, 3.232)),
])
def test_strand_and_coordinate_order(name, coords, values):
    record = {"codon_index": 0}
    citation, metric, table = track.conservation_evidence(sequence(name), 0, "standard", [record])
    assert track.REAL in citation["value"] and track.REAL in metric["note"]
    assert table["rows"][0][2:4] == [coords, round(sum(values)/3, 4)]
    assert record == {"codon_index": 0}


def test_real_and_proxy_report_same_shape(monkeypatch, tmp_path):
    payload = {"surrogate_fasta": fasta("panthera_leo_TRPV3"),
               "target_fasta": fasta("panthera_tigris_TRPV3"), "cds_start": 0}
    real = run(payload)
    monkeypatch.setattr(track, "CACHE", tmp_path / "missing.json")
    fallback = run(payload)
    for result, source in [(real, track.REAL), (fallback, track.LOCAL)]:
        citation = next(c for c in result["citations"] if c["id"] == "GN-S13")
        metric = next(m for m in result["metrics"] if m["id"] == "GN-M25")
        assert source in citation["value"] and source in metric["note"]
        assert citation["id"] in metric["cites"]
        assert metric["value"] > 0
    assert real["tables"][:-1] == fallback["tables"][:-1]
    assert real["tables"][-1]["columns"] == fallback["tables"][-1]["columns"]
    assert real["handoff"] == fallback["handoff"]
    for row in fallback["tables"][-1]["rows"]:
        assert len(row) == 5 and row[3] == "unknown"
    assert "missing" in metric["note"]


def test_partial_coverage_does_not_fill_gaps_or_change_ranking(monkeypatch, tmp_path):
    cache = json.loads(track.CACHE.read_text(encoding="utf-8"))
    cache["TRPV3"]["scores"]["3554731"][-1] = None
    path = tmp_path / "partial.json"
    path.write_text(json.dumps(cache), encoding="utf-8")
    monkeypatch.setattr(track, "CACHE", path)
    seq = sequence("panthera_leo_TRPV3")
    rows = [{"codon_index": i, "constraint": "constrained"} for i in range(2)]
    _, metric, table = track.conservation_evidence(seq, 0, "standard", rows)
    assert [r[1] for r in table["rows"]] == [track.LOCAL, track.REAL]
    assert track.LOCAL in metric["note"] and track.REAL in metric["note"]
    assert table["rows"][0][3:] == ["unknown", "constrained"]
    _, _, offset = track.conservation_evidence(seq, 3, "standard", rows[:1])
    assert offset["rows"][0][2:] == table["rows"][1][2:]


def test_uncovered_sequences_do_not_borrow_coordinates():
    seq = sequence("panthera_leo_TRPV3")
    for dna, start, code in [(seq[3:], 0, "standard"), (seq, 1, "standard"),
                              (sequence("thylacinus_cynocephalus_CYTB"), 0, "vertebrate_mitochondrial")]:
        _, metric, table = track.conservation_evidence(dna, start, code, [{"codon_index": 0}])
        assert table["rows"] == [[0, "unknown", "unknown", "unknown", "unknown"]]
        assert "unknown" in metric["note"] and track.REAL not in metric["note"]
