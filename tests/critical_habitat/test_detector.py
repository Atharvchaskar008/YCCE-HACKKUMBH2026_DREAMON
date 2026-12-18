import copy
from itertools import product

import pytest

from features.critical_habitat.feature import _graph, _tarjan, run
from features.habitat import feature as habitat
from shared.envelope import wrap
from .benchmark import bfs, brute


def values(result):
    return [m["value"] for m in result["metrics"]]


def stable(result):
    return {**result, "metrics": [m for m in result["metrics"] if not m.get("volatile")]}


def test_bridge_and_exact_ranking():
    before = run({"demo": "bridge"})
    assert values(before)[:4] == [19, 3, 1, 19]
    assert before["tables"][1]["rows"] == [
        [1, 2, 4, 2, "9 + 9", 81], [2, 2, 3, 2, "10 + 8", 80], [2, 2, 5, 2, "10 + 8", 80]]
    after = run({"demo": "bridge", "removed": [[1, 3]]})
    assert values(after)[:7] == [18, 0, 2, 9, 5.2632, 52.6316, 1]
    assert after["tables"][2]["rows"] == [[1, 9, 1, 19, 2], [2, 9, 1, 19, 2]]


def test_redundancy():
    assert values(run({"demo": "alternatives"}))[1:3] == [0, 1]
    assert values(run({"demo": "alternatives", "removed": [[0, 4]]}))[2] == 1
    assert values(run({"demo": "alternatives", "removed": [[0, 4], [3, 4]]}))[2] == 2


def test_highway_restore_reset():
    payload = {"demo": "continuous", "removed": []}
    before = run(payload)
    assert values(before)[1] == 0
    payload["removed"] = [[r, 4] for r in range(5)]
    assert values(run(payload))[:4] == [40, 0, 2, 20]
    payload["removed"].pop()
    assert values(run(payload))[2] == 1
    payload["removed"].clear()
    assert stable(run(payload)) == stable(before)


def test_fragments_and_simultaneous_disappearance():
    assert values(run({"demo": "fragmented"}))[2] == 4
    result = run({"grid": [[1, 1, 1, 0, 1]], "removed": [[0, 1], [0, 4]]})
    assert values(result)[2] == 2
    assert values(result)[6] == 1


def test_unknown_and_threshold():
    assert run({"demo": "unknown"})["tables"][3]["rows"][0][2] == 4
    result = run({"grid": [[0.5, None], [0.499, 1]]})
    assert values(result)[:4] == [2, 0, 2, 1]
    assert all(c["series"][0]["cells"][1] == [0, 1, None] for c in result["charts"])


@pytest.mark.parametrize("grid", [[[0]], [[None]], [[0, None]]])
def test_empty_habitat(grid):
    assert values(run({"grid": grid}))[:7] == [0, 0, 0, 0, "unknown", "unknown", 0]


def test_single():
    assert values(run({"grid": [[1]]}))[:4] == [1, 0, 1, 1]
    assert values(run({"grid": [[1]], "removed": [[0, 0]]}))[:7] == [0, 0, 0, 0, 100, 100, 0]


def test_deep_corridor():
    graph = _graph([[1] * 40000], 0.5)
    assert len(_tarjan(graph)[2]) == 39998


def test_exhaustive_small_graphs():
    for cells in product((0, 1), repeat=9):
        graph = _graph([cells[i:i+3] for i in range(0, 9, 3)], 0.5)
        labels, sizes, cuts = _tarjan(graph)
        assert sorted(sizes.values(), reverse=True) == bfs(graph)
        assert set(cuts) == brute(graph)
        for node, parts in cuts.items():
            others = [n for region, n in sizes.items() if region != labels[node]]
            assert sorted(parts + others, reverse=True) == bfs(graph, node)


@pytest.mark.parametrize("scenario", ["baseline", "stressed"])
def test_habitat_parity(scenario):
    config = {"seed": 7, "suitable_threshold": 0.56}
    existing = habitat.run(config)
    result = run({**config, "habitat": scenario})
    series = existing["charts"][int(scenario == "stressed")]["series"][0]
    assert series["cells"] == result["charts"][0]["series"][0]["cells"]
    grid = [[None] * series["cols"] for _ in range(series["rows"])]
    for r, c, x in series["cells"]:
        grid[r][c] = x
    patches = habitat._patches(grid, series["rows"], series["cols"], 0.56)
    assert values(result)[2:4] == [len(patches), max(patches, default=0)]


def test_contract_and_immutability():
    payload = {"seed": 42, "grid": [[1, 1, None]], "bounds": [70, 20, 71, 21], "removed": [[0, 1]]}
    original = copy.deepcopy(payload)
    result = run(payload)
    assert payload == original
    assert stable(result) == stable(run(payload))
    wrapped = wrap("critical_habitat", 42, payload, result, 1)
    assert wrapped["schema"] == "dreamon.result.v1"
    assert all(g["state"] == "open" for g in wrapped["gates"])
    for m in wrapped["metrics"]:
        assert m["cites"] and set(m["cites"]) <= {c["id"] for c in wrapped["citations"]}
        assert bool(m.get("volatile")) == (m["unit"] == "ms")
    for t in result["tables"]:
        for row in t["rows"]:
            assert len(row) == len(t["columns"])
            assert all(x is not None and x != "" for x in row)


@pytest.mark.parametrize("payload", [
    None, {"demo": "missing"}, {"grid": []}, {"grid": [[]]}, {"grid": [[0], [1, 1]]},
    {"grid": [[True]]}, {"grid": [[1.1]]}, {"grid": [[float("nan")]]}, {"grid": [["1"]]},
    {"grid": [[1] * 40001]}, {"grid": [[1]], "demo": "bridge"}, {"suitable_threshold": 0},
    {"seed": True}, {"habitat": "rain"}, {"removed": [[0, 3]]}, {"removed": [[-1, 1]]},
    {"removed": [[1.0, 0]]}, {"removed": "1"}, {"removed": [[0]]}, {"diagonal": True},
    {"grid": [[None]], "removed": [[0, 0]]}, {"bounds": [70, 20, 71, 21]},
    {"grid": [[1]], "bounds": [90, 0, 80, 1]}, {"grid": [[1]], "bounds": [70, 0, 71, 91]},
])
def test_invalid(payload):
    with pytest.raises(ValueError):
        run(payload)
