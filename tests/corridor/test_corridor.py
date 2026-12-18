"""Unit, determinism, negative, and planted-truth tests for features/corridor."""
import json
import sys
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
        # Strip runtime_ms before comparing determinism
        h1 = dict(r1["handoff"])
        h2 = dict(r2["handoff"])
        h1.pop("runtime_ms")
        h2.pop("runtime_ms")
        self.assertEqual(h1, h2)
        self.assertEqual(r1["tables"], r2["tables"])
        self.assertEqual(r1["charts"], r2["charts"])
        self.assertTrue(r1["citations"])

        # Every metric must cite at least one valid citation ID
        cite_ids = {c["id"] for c in r1["citations"]}
        for m in r1["metrics"]:
            self.assertTrue(m.get("cites"), f"metric {m['id']} has no cites")
            for cid in m["cites"]:
                self.assertIn(cid, cite_ids)

        # Envelope v2 gate validation must pass and sky_island default must connect >1 patch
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

        # Must never traverse any null/unknown cell
        grid = doc["suitability_grid"]
        for r, c in handoff["corridor_coords"]:
            self.assertIsNotNone(grid[r][c], f"corridor stepped onto unknown cell ({r},{c})")

        # Must route into the valley (row >= 3) rather than straight across the top ridge (row 0)
        rows_used = {r for r, _ in handoff["corridor_coords"]}
        self.assertTrue(any(r >= 3 for r in rows_used),
                        f"expected valley routing through row >= 3, got rows {sorted(rows_used)}")

        # Straight-line Euclidean cost across top ridge must be strictly higher than Dijkstra cost
        link_row = res["tables"][0]["rows"][0]
        dijkstra_cost = link_row[4]
        euclid_cost = link_row[5]
        self.assertIsInstance(euclid_cost, float)
        self.assertLess(dijkstra_cost, euclid_cost)

        # Connectivity gain gate must be met with evidence
        gates = {g["id"]: g for g in res["gates"]}
        self.assertEqual(gates["corridor-connectivity-gain"]["state"], "met")
        self.assertTrue(gates["corridor-connectivity-gain"].get("evidence"))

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

    def test_negative_inputs_raise_value_error(self):
        with self.assertRaises(ValueError):
            corridor.run({"rows": 2, "cols": 10})
        with self.assertRaises(ValueError):
            corridor.run({"resistance_power": 0.1})
        with self.assertRaises(ValueError):
            corridor.run({"custom_grid_json": "{not valid json"})
        with self.assertRaises(ValueError):
            corridor.run({"custom_grid_json": json.dumps({"suitability_grid": [[None]*4]*4})})


if __name__ == "__main__":
    unittest.main()
