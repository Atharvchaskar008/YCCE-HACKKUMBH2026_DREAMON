"""Known-answer synthetic checks for the DNA report and every plotted window."""
import random

import pytest

from features.genomics.feature import run


@pytest.mark.parametrize("offsets", [[], [10, 35, 60, 85], list(range(200, 400, 10)), [399]])
def test_dna_window_plot(offsets):
    first = "".join(random.Random(20260101).choices("ACGT", k=400))
    second = list(first)
    for i in offsets:
        second[i] = first[i].translate(str.maketrans("ATGC", "CGTA"))
    result = run({"surrogate_fasta": ">SYNTHETIC_A\n" + first,
                  "target_fasta": ">SYNTHETIC_B\n" + "".join(second)})
    metrics = {m["id"]: m["value"] for m in result["metrics"]}
    assert metrics["GN-M1"] == (400 - len(offsets)) / 4
    assert metrics["GN-M2"] == len(offsets)
    assert metrics["GN-M3"] == 0
    points = next(c for c in result["charts"] if c["id"] == "GN-C1")["series"][0]["points"]
    assert points == [[x, round(100 * sum(x <= i < x + 90 for i in offsets) / 90, 3)]
                      for x in [*range(0, 301, 30), 310]]
