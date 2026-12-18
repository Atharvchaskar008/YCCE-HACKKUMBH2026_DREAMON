"""Road footprint, independent trials, tie handling and reversibility."""
from copy import deepcopy
from itertools import product

import pytest

from features.critical_habitat.feature import _graph, run
from shared.envelope import wrap
from .benchmark import bfs


def rows(result, number):
    return next(t["rows"] for t in result["tables"] if t["id"] == f"CH-T{number}")


def metrics(result):
    return [m["value"] for m in result["metrics"] if not m.get("volatile")]


def test_highway_demo_and_reversal():
    payload = {"demo": "continuous", "highway": [[r, 4] for r in range(5)]}
    before = run({"demo": "continuous"})
    assert metrics(before) == [45, 0, 1, 45, 0, 0, 0]
    assert not rows(before, 8)
    road = run(payload)
    assert metrics(road) == [40, 0, 2, 20, 11.1111, 55.5556, 1]
    assert rows(road, 8)[0] == [1, 3, 5, 2, 1, 400]
    assert sorted(rows(road, 8)) == [[1, r, 5, 2, 1, 400] for r in range(1, 6)]
    payload["crossings"] = [[2, 4]]
    snapshot = deepcopy(payload)
    linked = run(payload)
    assert payload == snapshot
    assert metrics(linked) == [40, 2, 1, 40, 11.1111, 11.1111, 0]
    assert rows(linked, 9) == [[2, 1, 0]]
    assert not rows(linked, 8)
    assert rows(linked, 7)[2] == [3, 5, "underpass"]
    assert linked["charts"][0] == before["charts"][0]
    assert linked["charts"][1]["series"][0]["cells"][22] == [2, 4, 0]
    exported = wrap("critical_habitat", 42, payload, linked, 0)
    assert exported["tables"] == linked["tables"]
    assert exported["citations"] == linked["citations"]
    payload["crossings"].clear()
    assert run(payload)["tables"] == road["tables"]
    payload["highway"].remove([2, 4])
    assert metrics(run(payload))[:4] == [41, 3, 1, 41]
    payload["highway"].clear()
    assert run(payload)["tables"] == before["tables"]


def test_structure_types_survive_export_with_identical_area_and_connectivity():
    payload = {"grid": [[1] * 5], "highway": [[0, 1], [0, 3]], "crossings": [[0, 1], [0, 3]]}
    result = run({**payload, "overpasses": [[0, 3]]})
    assert rows(result, 7) == [[1, 2, "underpass"], [1, 4, "overpass"]]
    assert metrics(result) == metrics(run(payload))
    assert metrics(result)[:4] == [3, 1, 1, 3]
    with pytest.raises(ValueError, match="Overpasses"):
        run({**payload, "overpasses": [[0, 0]]})


def test_only_road_losses_are_eligible():
    for payload in ({"demo": "bridge"}, {"demo": "fragmented"},
                    {"demo": "bridge", "removed": [[1, 3]]}):
        assert not rows(run(payload), 8)
    mixed = run({"grid": [[1, 1, 1, 1, 1]], "removed": [[0, 1]], "highway": [[0, 3]]})
    assert rows(mixed, 8) == [[1, 1, 4, 3, 2, 1]]


def test_wide_road_and_diagonals_do_not_create_shortcuts():
    result = run({"demo": "continuous", "highway": [[r, c] for r in range(5) for c in [3, 4]]})
    assert rows(result, 9) == [[2, 2, 1]]
    assert not rows(result, 8)
    diagonal = run({"grid": [[1, None, 1], [0, 1, 0]], "highway": [[1, 1]]})
    assert not rows(diagonal, 8)
    assert diagonal["charts"][1]["series"][0]["cells"][1][2] is None


def test_rank_by_pairs_and_recompute_partial_reconnection():
    payload = {"grid": [[1] * 8], "highway": [[0, 1], [0, 5]]}
    assert rows(run(payload), 8) == [[1, 1, 6, 3, 2, 6], [2, 1, 2, 3, 2, 3]]
    partial = run({**payload, "crossings": [[0, 5]]})
    assert rows(partial, 9) == [[3, 2, 1]]
    assert rows(partial, 8) == [[1, 1, 2, 2, 1, 5]]
    complete = run({**payload, "crossings": payload["highway"]})
    assert rows(complete, 9) == [[3, 1, 0]]


def test_crossing_connects_four_sides_once():
    result = run({"grid": [[0, 1, 0], [1, 1, 1], [0, 1, 0]], "highway": [[1, 1]]})
    assert rows(result, 8) == [[1, 2, 2, 4, 1, 6]]


@pytest.mark.parametrize("payload", [
    {"grid": [[None]], "highway": [[0, 0]]},
    {"grid": [[0.499]], "highway": [[0, 0]], "crossings": [[0, 0]]},
    {"crossings": [[1, 3]], "removed": [[1, 3]]},
    {"highway": [[-1, 1]]}, {"highway": "road"}, {"crossings": [[False, 0]]},
])
def test_invalid_road_and_crossings(payload):
    with pytest.raises(ValueError):
        run(payload)


def test_all_small_road_patterns_against_physical_reopening():
    grid = [[1] * 3 for _ in range(3)]
    graph = _graph(grid, 0.5)
    for mask in product((False, True), repeat=9):
        roads = {v for v, road in zip(graph, mask) if road}
        open_graph = {v: set(neighbours) - roads for v, neighbours in graph.items() if v not in roads}
        count = len(bfs(open_graph))
        expected = {}
        for site in roads:
            # Independently reopen a node for BFS. It changes reachability
            # exactly like a one-cell bypass, but has no habitat area here.
            neighbours = set(graph[site]) - roads
            trial = {v: edges | {site} if v in neighbours else edges
                     for v, edges in open_graph.items()}
            trial[site] = neighbours
            after = len(bfs(trial))
            if after < count:
                expected[site] = after
        payload = {"grid": grid, "highway": [list(v) for v in sorted(roads)]}
        actual = {(r-1, c-1): after for _, r, c, _, after, _ in rows(run(payload), 8)}
        assert actual == expected
        for site, after in expected.items():
            result = run({**payload, "crossings": [list(site)]})
            assert metrics(result)[2] == after
            assert metrics(result)[0] == len(open_graph)
