"""Unit, determinism, topology, scale, negative, and planted-truth tests for features/corridor."""
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from features.corridor import feature as corridor  # noqa: E402
from shared.envelope import wrap  # noqa: E402

FIXTURE_PATH = ROOT / "data" / "corridor" / "planted_corridor_scenario.json"


class TestCorridorPlanner(unittest.TestCase):
    def test_coupled_habitat_run_and_determinism(self):
        payload = {"seed": 20260101, "warming_c": 2.5, "rows": 24, "cols": 32}
        r1 = corridor.run(payload)
        r2 = corridor.run(payload)
        h1 = dict(r1["handoff"])
        h2 = dict(r2["handoff"])
        h1.pop("runtime_ms")
        h2.pop("runtime_ms")
        self.assertEqual(h1, h2)
        self.assertEqual(r1["tables"], r2["tables"])
        self.assertEqual(r1["charts"], r2["charts"])
        self.assertTrue(r1["citations"])

        cite_ids = {c["id"] for c in r1["citations"]}
        for m in r1["metrics"]:
            self.assertTrue(m.get("cites"), f"metric {m['id']} has no cites")
            for cid in m["cites"]:
                self.assertIn(cid, cite_ids)

        self.assertGreater(r1["handoff"]["corridor_cells"], 0)
        self.assertGreater(r1["handoff"]["connectivity_after"], r1["handoff"]["connectivity_before"])
        for row in r1["tables"][0]["rows"]:
            if isinstance(row[5], (int, float)):
                self.assertLessEqual(row[4], row[5], "Dijkstra must never exceed straight-line cost")
        env = wrap("corridor", 20260101, payload, r1, 10)
        self.assertEqual(env["schema"], "dreamon.result.v1")

    def test_planted_valley_beats_ridge_and_avoids_unknowns(self):
        raw = FIXTURE_PATH.read_text(encoding="utf-8")
        doc = json.loads(raw)
        res = corridor.run({
            "seed": 42,
            "custom_grid_json": raw,
            "resistance_power": 2.0,
            "slope_weight": 0.5,
            "min_patch_cells": 3,
        })
        handoff = res["handoff"]
        self.assertEqual(handoff["connectivity_before"], 0.5)
        self.assertEqual(handoff["connectivity_after"], 1.0)
        self.assertGreater(handoff["k_after"], handoff["k_before"])

        grid = doc["suitability_grid"]
        for r, c in handoff["corridor_coords"]:
            self.assertIsNotNone(grid[r][c], f"corridor stepped onto unknown cell ({r},{c})")

        rows_used = {r for r, _ in handoff["corridor_coords"]}
        self.assertTrue(any(r >= 3 for r in rows_used),
                        f"expected valley routing through row >= 3, got rows {sorted(rows_used)}")

        link_row = res["tables"][0]["rows"][0]
        dijkstra_cost = link_row[4]
        euclid_cost = link_row[5]
        self.assertIsInstance(euclid_cost, float)
        self.assertLess(dijkstra_cost, euclid_cost)

        gates = {g["id"]: g for g in res["gates"]}
        self.assertEqual(gates["corridor-connectivity-gain"]["state"], "met")
        self.assertTrue(gates["corridor-connectivity-gain"].get("evidence"))

    def test_three_patch_kruskal_mst_drops_redundant_cycle(self):
        # 3 distinct patches arranged so P1<->P2 and P2<->P3 are cheap, P1<->P3 is blocked/expensive
        tri_grid = {
            "name": "three-patch-mst",
            "suitable_threshold": 0.6,
            "suitability_grid": [
                [0.8, 0.8, 0.4, 0.8, 0.8, 0.4, 0.8, 0.8],
                [0.8, 0.8, 0.4, 0.8, 0.8, 0.4, 0.8, 0.8],
                [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
                [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            ],
        }
        res = corridor.run({"seed": 11, "custom_grid_json": json.dumps(tri_grid), "min_patch_cells": 3})
        # 3 patches -> MST must select exactly P-1 = 2 links (no 3rd cycle edge)
        self.assertEqual(len(res["tables"][0]["rows"]), 2)
        self.assertEqual(res["handoff"]["corridor_cells"], 2)
        self.assertEqual(res["handoff"]["connectivity_after"], 1.0)

    def test_habitat_coupled_mode_runs_cleanly(self):
        payload = {"seed": 20260101, "warming_c": 2.5, "landscape_mode": "habitat_coupled", "min_patch_cells": 1}
        res = corridor.run(payload)
        self.assertIn("Coupled habitat warmed grid", res["citations"][0]["value"])
        env = wrap("corridor", 20260101, payload, res, 5)
        self.assertEqual(env["feature"], "corridor")

    def test_eight_way_diagonal_movement_and_consistency(self):
        diag_grid = {
            "name": "diagonal-step",
            "suitable_threshold": 0.6,
            "suitability_grid": [
                [0.8, 0.8, 0.1, 0.1, 0.1],
                [0.8, 0.8, 0.4, 0.1, 0.1],
                [0.1, 0.1, 0.1, 0.8, 0.8],
                [0.1, 0.1, 0.1, 0.8, 0.8],
            ],
        }
        res = corridor.run({
            "seed": 5,
            "custom_grid_json": json.dumps(diag_grid),
            "allow_diagonal": True,
            "min_patch_cells": 3,
        })
        self.assertEqual(res["handoff"]["connectivity_after"], 1.0)
        for row in res["tables"][0]["rows"]:
            if isinstance(row[5], (int, float)):
                self.assertLessEqual(row[4], row[5])

    def test_corridor_buffer_expands_only_surveyed_matrix_cells(self):
        buf_grid = {
            "name": "buffer-check",
            "suitable_threshold": 0.6,
            "suitability_grid": [
                [0.8, 0.8, None, 0.8, 0.8],
                [0.8, 0.8, 0.40, 0.8, 0.8],
                [0.1, 0.1, 0.30, 0.1, 0.1],
                [0.1, 0.1, 0.10, 0.1, 0.1],
            ],
        }
        res0 = corridor.run({"seed": 9, "custom_grid_json": json.dumps(buf_grid), "corridor_buffer": 0})
        res1 = corridor.run({"seed": 9, "custom_grid_json": json.dumps(buf_grid), "corridor_buffer": 1})
        self.assertEqual(res0["handoff"]["corridor_cells"], 1)
        self.assertEqual(res1["handoff"]["corridor_cells"], 2)  # adds (2,2), skips (0,2)=None and patches
        self.assertNotIn([0, 2], res1["handoff"]["corridor_coords"])

    def test_single_patch_returns_partial_gate_without_corridor(self):
        single = {
            "name": "one-big-patch",
            "suitable_threshold": 0.5,
            "suitability_grid": [
                [0.8, 0.8, 0.8, 0.8],
                [0.8, 0.8, 0.8, 0.8],
                [0.2, 0.2, 0.2, 0.2],
                [0.2, 0.2, 0.2, 0.2],
            ],
        }
        res = corridor.run({"seed": 3, "custom_grid_json": json.dumps(single)})
        self.assertEqual(res["handoff"]["corridor_cells"], 0)
        gates = {g["id"]: g for g in res["gates"]}
        self.assertEqual(gates["corridor-connectivity-gain"]["state"], "partial")

    def test_all_unknown_barrier_blocks_cleanly(self):
        blocked_grid = {
            "name": "wall-of-unknowns",
            "suitable_threshold": 0.5,
            "suitability_grid": [
                [0.8, 0.8, None, 0.8, 0.8],
                [0.8, 0.8, None, 0.8, 0.8],
                [0.1, 0.1, None, 0.1, 0.1],
                [0.1, 0.1, None, 0.1, 0.1],
            ],
        }
        res = corridor.run({"seed": 7, "custom_grid_json": json.dumps(blocked_grid), "min_patch_cells": 3})
        self.assertEqual(res["handoff"]["corridor_cells"], 0)
        gates = {g["id"]: g for g in res["gates"]}
        self.assertEqual(gates["corridor-connectivity-gain"]["state"], "open")
        self.assertEqual(gates["unknown-barrier-isolation"]["state"], "met")

    def test_custom_grid_string_unknown_and_missing_elevation(self):
        str_grid = {
            "name": "string-unknowns",
            "suitable_threshold": 0.6,
            "suitability_grid": [
                [0.8, 0.8, "unknown", 0.8, 0.8],
                [0.8, 0.8, "UNKNOWN", 0.8, 0.8],
                [0.3, 0.4, 0.45, 0.4, 0.3],
                [0.1, 0.1, 0.1, 0.1, 0.1],
            ],
        }
        res = corridor.run({"seed": 12, "custom_grid_json": json.dumps(str_grid), "min_patch_cells": 3})
        self.assertNotIn([0, 2], res["handoff"]["corridor_coords"])
        self.assertNotIn([1, 2], res["handoff"]["corridor_coords"])
        self.assertEqual(res["handoff"]["connectivity_after"], 1.0)
        # Straight line crossed string "unknown" -> CO-T1 euclidean_cost must be "unknown"
        self.assertEqual(res["tables"][0]["rows"][0][5], "unknown")

    def test_unknown_metrics_never_zero_when_straight_line_blocked(self):
        res = corridor.run({"seed": 20260101, "warming_c": 2.5, "rows": 24, "cols": 32})
        # On default sky_island, Link 3 straight line hits an unknown barrier -> "unknown", never 0
        euclid_vals = [row[5] for row in res["tables"][0]["rows"]]
        self.assertIn("unknown", euclid_vals)

    def test_max_scale_2000_cell_latency_budget(self):
        t0 = time.perf_counter()
        res = corridor.run({"seed": 20260101, "warming_c": 2.5, "rows": 40, "cols": 50})
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 1000.0, f"40x50 grid took {elapsed_ms:.1f} ms")
        self.assertGreater(res["handoff"]["corridor_cells"], 0)

    def test_negative_inputs_raise_value_error(self):
        bad_cases = [
            {"rows": 2, "cols": 10},
            {"resistance_power": 0.1},
            {"landscape_mode": "invalid_mode"},
            {"custom_grid_json": "{not valid json"},
            {"custom_grid_json": json.dumps({"suitability_grid": [[None] * 4] * 4})},
            {"custom_grid_json": json.dumps({"suitability_grid": [[0.1] * 4] * 4, "suitable_threshold": 0.8})},
            {"custom_grid_json": json.dumps({"suitability_grid": [[1.5] * 4] * 4})},
            {"custom_grid_json": json.dumps({"suitability_grid": [[0.5] * 50] * 41})},
            {"custom_grid_json": json.dumps({"suitability_grid": [[0.5] * 4] * 4, "elevation_grid": [[0.0] * 4] * 3})},
        ]
        for payload in bad_cases:
            with self.assertRaises(ValueError, msg=f"Expected ValueError for {payload}"):
                corridor.run(payload)


if __name__ == "__main__":
    unittest.main()
