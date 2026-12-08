"""Verify that expected trail flow respects difficulty and conserves trips."""

import json
from pathlib import Path
import unittest

from ski_resort_simulator.trail_flow import expected_flow


class TrailFlowTests(unittest.TestCase):
    """Use the schematic fork and merge as a hand-calculated check."""

    def test_fork_merge_and_return_shares(self):
        """Only intermediates use the harder branch."""
        scenario = json.loads((Path(__file__).resolve().parents[1]
                               / "configs/flow/example.json").read_text())
        result = expected_flow(**scenario)
        self.assertEqual(result["node_visits"]["Junction"], 100)
        self.assertEqual(result["trail_visits"]["west"], 42)
        self.assertEqual(result["returns"], {"Middle": 42, "Base": 58})

        scenario["preferences"]["beginner"] = {}
        blocked = expected_flow(**scenario)
        self.assertEqual(blocked["blocked"], {"Summit": 30})
        self.assertEqual(sum(blocked["returns"].values()), 70)

    def test_sample_uses_branch_override_at_the_next_junction(self):
        """An explicit route weight changes the choice after the first fork."""
        from random import Random
        from ski_resort_simulator.trail_flow import prepare_network, sample_route

        scenario = json.loads((Path(__file__).resolve().parents[1]
                               / "configs/flow/example.json").read_text())
        _, branches, _ = prepare_network(scenario["layout"], scenario["preferences"])
        weights = {"easy": 1, "intermediate": 1, "east": 0, "middle": 0}
        path = list(sample_route(branches, "Summit", weights, Random(597)))
        self.assertEqual([route["id"] for route in path], ["west", "west-link", "base"])
