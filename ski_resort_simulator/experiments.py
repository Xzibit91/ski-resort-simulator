"""Run matched Monte Carlo comparisons of Gondola A boarding rules."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
from random import Random
from statistics import mean

from .baseline import Operations, simulate_day


OPENING_SURGE = (.32, .20, .15, .11, .09, .07, .06)


def compare(operations: Operations, demand: dict, days: int = 12, seed: int | None = None) -> list[dict]:
    """Compare boarding policies under two arrival patterns."""
    if days < 2:
        raise ValueError("At least two simulated days are required.")
    replay_rng = Random(seed) if seed is not None else None
    day_rngs = [Random(replay_rng.getrandbits(64)) if replay_rng is not None else Random()
                for _ in range(days)]
    results = []
    profiles = {"Morning-weighted": demand["hourly_arrival_probabilities"],
                "Opening surge": OPENING_SURGE}
    for profile, probabilities in profiles.items():
        scenario = dict(demand, hourly_arrival_probabilities=probabilities)
        for day, day_rng in enumerate(day_rngs, 1):
            for policy, seats in (("none", 0), ("fixed", 1), ("fixed", 3), ("dynamic", 1)):
                settings = replace(operations, reservation=policy, reserved_seats=seats,
                                   route_response=0.0)
                result = simulate_day(settings, scenario, day_rng)
                base, middle = (result["stations"][station] for station in ("Base", "Middle"))
                waits = [value for value in (base["p95_wait_min"], middle["p95_wait_min"])
                         if value is not None]
                results.append({
                    "profile": profile, "response": settings.route_response, "headway_seconds": settings.headway * 60,
                    "day": day, "root_seed": seed, "policy": policy, "seat_limit": seats,
                    "middle_alight_scale": 1.0,
                    "base_p95": base["p95_wait_min"], "middle_p95": middle["p95_wait_min"],
                    "worst_p95": max(waits) if len(waits) == 2 else None,
                    "base_queued": base["still_queued_at_close"],
                    "middle_queued": middle["still_queued_at_close"],
                    "utilization": mean([base["segment_utilization"], middle["segment_utilization"]]),
                    "unused_reserved": result["unused_reserved_seats"],
                    "upper_mean_occupancy": result["average_skiers_on_slope"]["Upper"],
                    "lower_mean_occupancy": result["average_skiers_on_slope"]["Lower"],
                })
    return results


def main() -> None:
    """Write a row per simulated day, policy, and scenario."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=12)
    parser.add_argument("--visitors", type=int, default=1750)
    parser.add_argument("--seed", type=int, help="Replay a previous experiment seed")
    parser.add_argument("--output", type=Path, default=Path("policy-results.json"))
    args = parser.parse_args()
    if args.days < 2 or args.visitors < 1:
        parser.error("Use at least two days and a positive visitor count.")
    operations = Operations(**json.loads(Path("configs/gondola_a.json").read_text()))
    demand = json.loads(Path("configs/demand/songhua_lake.json").read_text())
    args.output.write_text(json.dumps(compare(operations, dict(demand, daily_visitors=args.visitors),
                                              args.days, seed=args.seed), indent=2) + "\n")


if __name__ == "__main__":
    main()
