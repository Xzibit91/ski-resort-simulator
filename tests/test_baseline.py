"""Check the middle-station boarding rule and seeded day behavior."""
import unittest

from ski_resort_simulator.baseline import Operations, middle_boarding_capacity, simulate_day


class BaselineTests(unittest.TestCase):
    """Check empty seats and queue conservation in small scenarios."""

    def test_middle_seats(self):
        self.assertEqual(middle_boarding_capacity(8, 8, 2), 2)
        self.assertEqual(middle_boarding_capacity(8, 8, 0), 0)

    def test_seed_and_closing(self):
        ops = Operations(8, 10, 5, 4, 1, {"beginner": 0}, {"beginner": 1},
                         (5, 5), (5, 5))
        demand = {"daily_visitors": 100, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1]}
        result = simulate_day(ops, demand, seed=597)
        self.assertEqual(result, simulate_day(ops, demand, seed=597))
        base = result["stations"]["Base"]
        self.assertEqual(base["boardings"] + base["still_queued_at_close"], 100)
        self.assertGreater(base["still_queued_at_close"], 0)
        self.assertEqual(result["stations"]["Middle"]["boardings"], 0)
        opening = result["opening_base"]["other"]
        self.assertEqual(opening["count"], 100)
        self.assertAlmostEqual(opening["wait_minutes"], result["other_queue_minutes"])

    def test_comfort_target_limits_new_boarders(self):
        """A six-person target can leave seats open even with a queue."""
        ops = Operations(8, 10, 5, 4, 1, {"beginner": 0}, {"beginner": 1},
                         (5, 5), (5, 5),
                         {"targets": [6], "wait_minutes": [1], "probabilities": [[1]]})
        demand = {"daily_visitors": 100, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1]}
        base = simulate_day(ops, demand, seed=597)["stations"]["Base"]
        self.assertEqual(max(base["cabin_load_counts"]), 6)
        self.assertGreater(base["comfort_unfilled_seats_with_queue"], 0)
        self.assertEqual(base["boardings"] + base["still_queued_at_close"], 100)

    def test_reservation_changes_capacity_only_when_enabled(self):
        """An empty middle queue receives no dynamic reservation."""
        from dataclasses import replace

        ops = Operations(8, 10, 5, 4, 1, {"beginner": 0}, {"beginner": 1},
                         (5, 5), (5, 5))
        demand = {"daily_visitors": 100, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1]}
        control = simulate_day(ops, demand, seed=597)
        dynamic = simulate_day(replace(ops, reservation="dynamic", reserved_seats=2), demand, seed=597)
        fixed = simulate_day(replace(ops, reservation="fixed", reserved_seats=2), demand, seed=597)
        self.assertEqual(dynamic, control)
        self.assertEqual(fixed["stations"]["Base"]["boardings"], 30)
        self.assertEqual(fixed["reserved_seats"], fixed["unused_reserved_seats"])

    def test_route_network_decides_where_skiers_return(self):
        """A configured branch sends summit descents to Middle."""
        ops = Operations(8, 1, 2, 2, 1, {"beginner": 0}, {"beginner": 0},
                         (5, 5), (5, 5))
        demand = {"daily_visitors": 10, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1], "arrival_cutoff_minute": 10}
        network = {
            "nodes": ["Summit", "Fork", "Middle"],
            "return_nodes": ["Middle"],
            "trails": [
                {"id": "first", "start": "Summit", "end": "Fork",
                 "difficulty": "easy", "minutes": 1},
                {"id": "second", "start": "Fork", "end": "Middle",
                 "difficulty": "easy", "minutes": 1},
            ],
            "preferences": {"beginner": {"easy": 1}},
        }
        result = simulate_day(ops, demand, seed=597, route_network=network)
        self.assertEqual(result["graph_returns"], {"Middle": 10})
        self.assertEqual(result["branch_visits"], {"first": 10, "second": 10})

    def test_express_does_not_board_middle_bound_skiers(self):
        """A full express schedule still leaves middle-bound riders for local cabins."""
        from dataclasses import replace
        ops = Operations(8, 10, 5, 4, 1, {"beginner": 1}, {"beginner": 1},
                         (5, 5), (5, 5))
        demand = {"daily_visitors": 100, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1]}
        result = simulate_day(replace(ops, express_after=2), demand, seed=597)
        self.assertEqual(result["express_departures"], 2)
        self.assertEqual(result["stations"]["Base"]["boardings"], 24)
        self.assertEqual(result["stations"]["Middle"]["boardings"], 0)

    def test_priority_purchase_labels_match_control(self):
        """The paid and unpaid days track the same willing-to-pay cohort."""
        from dataclasses import replace
        ops = Operations(8, 10, 5, 4, 1, {"beginner": 0}, {"beginner": 1},
                         (5, 5), (5, 5), priority_price=130)
        demand = {"daily_visitors": 100, "skill_probabilities": {"beginner": 1},
                  "hourly_arrival_probabilities": [1]}
        control = simulate_day(ops, demand, seed=597)
        paid = simulate_day(replace(ops, priority_seats=1), demand, seed=597)
        self.assertEqual(control["priority_buyers"], 0)
        self.assertEqual(control["willing_count"], paid["priority_buyers"])
        for group in ("willing", "other"):
            self.assertEqual(control["opening_base"][group]["count"], paid["opening_base"][group]["count"])
        self.assertLess(paid["willing_queue_minutes"], control["willing_queue_minutes"])
