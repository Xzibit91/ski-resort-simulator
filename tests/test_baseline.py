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
        result = simulate_day(ops, demand)
        self.assertEqual(result, simulate_day(ops, demand))
        base = result["stations"]["Base"]
        self.assertEqual(base["boardings"] + base["still_queued_at_close"], 100)
        self.assertGreater(base["still_queued_at_close"], 0)
        self.assertEqual(result["stations"]["Middle"]["boardings"], 0)
