"""
Tests for the two habitat tools: Find weak links and Reconnect habitats.

Both reuse features/habitat for terrain, suitability and patch finding, so these
tests check the new logic only: bridge detection, the removal-and-restore
scenario, corridor compatibility, and the honest treatment of unknown ground.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from features.corridors.feature import run as corridors_run  # noqa: E402
from features.weaklinks.feature import _bridges, _components  # noqa: E402
from features.weaklinks.feature import run as weaklinks_run  # noqa: E402

SMALL = {"rows": 18, "cols": 24, "seed": 20260101}


# --------------------------------------------------------------- bridges
def test_a_hand_built_dumbbell_finds_the_whole_neck():
    """
    Two blobs joined by a one-cell-wide neck. Every cell of the neck is a
    bridge, and so is the cell in each blob that the neck hangs off, because
    losing that one cell strands the neck too.
    """
    g = [[0.0] * 7 for _ in range(3)]
    for c in (0, 1):
        for r in (0, 1, 2):
            g[r][c] = 0.9
    for c in (5, 6):
        for r in (0, 1, 2):
            g[r][c] = 0.9
    g[1][2] = g[1][3] = g[1][4] = 0.9  # the neck
    found = _bridges(g, 3, 7, 0.5)
    cells = {tuple(b["cell"]) for b in found}
    assert cells == {(1, 1), (1, 2), (1, 3), (1, 4), (1, 5)}
    for b in found:
        assert b["fragments"] == 2
    # the middle of the neck strands the smaller remaining side, never the whole map
    middle = next(b for b in found if tuple(b["cell"]) == (1, 3))
    assert middle["isolated_cells"] == 7


def test_a_solid_block_has_no_bridges():
    g = [[0.9] * 6 for _ in range(6)]
    assert _bridges(g, 6, 6, 0.5) == []


def test_unknown_cells_never_join_a_patch():
    g = [[0.9, None, 0.9], [0.9, None, 0.9], [0.9, None, 0.9]]
    _lab, comps = _components(g, 3, 3, 0.5)
    assert len(comps) == 2, "an unknown column must separate the two sides"
    assert all(len(m) == 3 for m in comps)


def test_severity_counts_the_smaller_side():
    """A neck between a big blob and a small one isolates the small one."""
    g = [[0.0] * 8 for _ in range(3)]
    for c in range(0, 4):
        for r in range(3):
            g[r][c] = 0.9          # 12 cells
    g[1][4] = 0.9                  # the neck
    g[1][5] = 0.9                  # a 1-cell tail
    found = {tuple(b["cell"]): b for b in _bridges(g, 3, 8, 0.5)}
    assert (1, 4) in found
    assert found[(1, 4)]["isolated_cells"] == 1


# ------------------------------------------------- removal and restoration
def test_removing_the_worst_weak_link_splits_the_network():
    base = weaklinks_run(dict(SMALL, removed_cells=[]))
    worst = base["tables"][0]["rows"][0]
    assert worst[0] == 1, "the table must be ranked worst first"
    cell = [worst[1], worst[2]]

    cut = weaklinks_run(dict(SMALL, removed_cells=[cell]))
    before = {m["id"]: m["value"] for m in base["metrics"]}
    after = {m["id"]: m["value"] for m in cut["metrics"]}
    assert after["WL-M5"] > 0, "removing a bridge must raise the patch count"
    assert after["WL-M4"] > before["WL-M3"]
    assert after["WL-M7"] < before["WL-M6"], "the largest patch must shrink"


def test_restoring_reproduces_the_original_network_exactly():
    base = weaklinks_run(dict(SMALL, removed_cells=[]))
    worst = base["tables"][0]["rows"][0]
    weaklinks_run(dict(SMALL, removed_cells=[[worst[1], worst[2]]]))
    restored = weaklinks_run(dict(SMALL, removed_cells=[]))
    assert [m["value"] for m in restored["metrics"]] == \
           [m["value"] for m in base["metrics"]]
    assert restored["headline"] == base["headline"]


def test_removing_an_unsuitable_cell_changes_nothing_and_says_so():
    base = weaklinks_run(dict(SMALL, removed_cells=[]))
    # find a cell that is known but below the threshold
    grid = next(c for c in base["charts"] if c["id"] == "WL-C1")["series"][0]["cells"]
    dud = next(c for c in grid if isinstance(c[2], (int, float)) and c[2] < 0.5)
    out = weaklinks_run(dict(SMALL, removed_cells=[[dud[0], dud[1]]]))
    vals = {m["id"]: m["value"] for m in out["metrics"]}
    assert vals["WL-M5"] == 0
    statuses = [r[2] for r in out["tables"][1]["rows"]]
    assert any("ignored" in str(s) for s in statuses)


def test_a_removal_outside_the_grid_is_refused():
    with pytest.raises(ValueError, match="outside"):
        weaklinks_run(dict(SMALL, removed_cells=[[999, 999]]))


def test_too_many_removals_are_refused():
    with pytest.raises(ValueError, match="caps removals"):
        weaklinks_run(dict(SMALL, removed_cells=[[0, i] for i in range(50)]))


def test_weaklinks_reports_unknown_cells_as_unknown():
    out = weaklinks_run(dict(SMALL, unsurveyed_pct=12))
    unknown = {m["id"]: m["value"] for m in out["metrics"]}["WL-M10"]
    grid = next(c for c in out["charts"] if c["id"] == "WL-C1")["series"][0]["cells"]
    assert unknown == sum(1 for c in grid if c[2] is None)
    assert unknown > 0


# ------------------------------------------------------------- corridors
CORRIDOR = dict(SMALL, suitable_threshold=0.55, corridor_min_hsi=0.25, max_corridors=3)


def test_every_offered_corridor_is_compatible():
    out = corridors_run(dict(CORRIDOR))
    rows = [r for r in out["tables"][0]["rows"] if r[0] != "unknown"]
    assert rows, "this fixture must produce at least one corridor"
    for r in rows:
        assert r[7] == "compatible"
        assert float(r[6]) >= CORRIDOR["corridor_min_hsi"], \
            "no cell on an offered route may fall below the compatibility floor"


def test_restoring_the_corridors_raises_connectivity():
    out = corridors_run(dict(CORRIDOR))
    v = {m["id"]: m["value"] for m in out["metrics"]}
    assert v["CO-M6"] < v["CO-M5"], "restoration must leave fewer separate patches"
    assert v["CO-M8"] > v["CO-M7"], "the largest patch must grow"
    assert v["CO-M10"] > v["CO-M9"], "connectivity must rise"
    assert v["CO-M2"] > 0, "a corridor costs land to restore"


def test_a_floor_at_or_above_the_threshold_is_refused():
    with pytest.raises(ValueError, match="must be below"):
        corridors_run(dict(CORRIDOR, corridor_min_hsi=0.55))


def test_an_already_connected_landscape_is_refused_with_a_reason():
    with pytest.raises(ValueError, match="already one connected patch"):
        corridors_run(dict(SMALL, suitable_threshold=0.05, corridor_min_hsi=0.01))


def test_corridors_never_route_through_unsurveyed_ground():
    out = corridors_run(dict(CORRIDOR, unsurveyed_pct=20))
    plan = next(c for c in out["charts"] if c["id"] == "CO-C3")["series"][0]["cells"]
    unknown = {(c[0], c[1]) for c in plan if c[2] is None}
    restored = {(c[0], c[1]) for c in plan if c[2] == 1.0}
    assert unknown, "this fixture must leave some ground unsurveyed"
    assert not (unknown & restored), "no restored cell may sit on unsurveyed ground"


def test_both_tools_cite_every_figure():
    for out in (weaklinks_run(dict(SMALL)), corridors_run(dict(CORRIDOR))):
        assert out["citations"], "the contract requires at least one citation"
        ids = {c["id"] for c in out["citations"]}
        for m in out["metrics"]:
            for cid in m.get("cites", []):
                assert cid in ids, f"{m['id']} cites {cid}, which is not a source"
        assert out["assumptions"] and out["limitations"]


def test_both_tools_are_deterministic_for_a_seed():
    a = weaklinks_run(dict(SMALL))
    b = weaklinks_run(dict(SMALL))
    assert [m["value"] for m in a["metrics"]] == [m["value"] for m in b["metrics"]]
    c = corridors_run(dict(CORRIDOR))
    d = corridors_run(dict(CORRIDOR))
    assert c["tables"][0]["rows"] == d["tables"][0]["rows"]


def test_the_before_and_after_maps_share_one_colour_domain():
    """A before/after pair must be drawn on one scale or the comparison lies."""
    for out, pair in ((weaklinks_run(dict(SMALL)), ("WL-C1", "WL-C3")),
                      (corridors_run(dict(CORRIDOR)), ("CO-C1", "CO-C2"))):
        charts = {c["id"]: c for c in out["charts"]}
        a = charts[pair[0]]["series"][0]["domain"]
        b = charts[pair[1]]["series"][0]["domain"]
        assert a == b == [0, 1]
