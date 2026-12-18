from pathlib import Path

import pytest

from features.inspector import feature, copilot


def test_file_measurements_never_depend_on_demo_curves(monkeypatch):
    def reject(*args):
        pytest.fail("Measurement-only reports must never generate a simulation")

    monkeypatch.setattr(feature, "build_illustrative_simulation", reject)
    folder = Path(__file__).resolve().parents[1] / "real_data" / "genomics"
    counts = []
    for path in folder.glob("*TRPV3*.fasta"):
        raw = path.read_text(encoding="utf-8")
        result = feature.inspect_and_simulate({"measurements_only": True, "fasta_text": raw})
        ctx = result["assessment_context"]
        stats = ctx["dataset_statistics"]
        seq = "".join(raw.splitlines()[1:]).upper()
        assert stats["sequence_length"] == len(seq)
        assert all(stats["counts"][base] == seq.count(base) for base in "ACGT")
        counts.append(stats["counts"])
        assert "illustrative_simulation" not in ctx and "species" not in ctx
        assert "illustrative_simulation" not in result
        assert "survival" in copilot.ask_copilot(ctx, "Summarise this assessment.")["assessment_summary"]
    assert len(counts) >= 2 and counts[0] != counts[1]


@pytest.mark.parametrize("text", ["", "  ", ">header", "%PDF-1.7", ">bad\n123"])
def test_invalid_upload_never_falls_back_to_demo(text):
    with pytest.raises(ValueError):
        feature.inspect_and_simulate({"measurements_only": True, "use_demo": True, "fasta_text": text})
