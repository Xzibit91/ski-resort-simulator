"""Explore express scheduling and paid Base boarding on matched busy days."""

import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
from random import Random
from statistics import mean

from .baseline import Operations, simulate_day


def compare_alternatives(operations: Operations, demand: dict, days: int = 8, seed: int | None = None) -> dict:
    """Return average daily results for the express and price sweeps."""
    if days < 2:
        raise ValueError("Use at least two matched days.")
    replay_rng = Random(seed) if seed is not None else None
    day_rngs = [Random(replay_rng.getrandbits(64)) if replay_rng is not None else Random()
                for _ in range(days)]
    operations = replace(operations, reservation="none", reserved_seats=0,
                         express_after=0, priority_price=0, priority_seats=0)
    demand = dict(demand, daily_visitors=1750)
    express_rows, price_rows = [], []
    for headway in (.2, .5):
        settings = replace(operations, headway=headway)
        for interval in (0, 2, 3, 4, 5):
            runs = [simulate_day(replace(settings, express_after=interval), demand, day_rng)
                    for day_rng in day_rngs]
            express_rows.append({
                "headway_s": headway * 60, "ordinary_between_express": interval,
                "base_p95": mean(r["stations"]["Base"]["p95_wait_min"] for r in runs),
                "middle_p95": mean(r["stations"]["Middle"]["p95_wait_min"] for r in runs),
                "mean_queue_min_per_skier": mean(r["queue_minutes"] / 1750 for r in runs),
                "queued_at_close": mean(sum(s["still_queued_at_close"]
                                            for s in r["stations"].values()) for r in runs),
            })
    for willingness, price in product((40, 70, 110), (30, 60, 90, 120, 150)):
        settings = replace(operations, headway=.5, willingness_mean=willingness,
                           priority_price=price)
        paired = [(simulate_day(settings, demand, day_rng),
                   simulate_day(replace(settings, priority_seats=1), demand, day_rng))
                  for day_rng in day_rngs]
        total_buyers = sum(paid["priority_buyers"] for _, paid in paired)
        buyer_saved = sum(control["willing_queue_minutes"] - paid["willing_queue_minutes"]
                          for control, paid in paired)
        regular_extra = sum(paid["other_queue_minutes"] - control["other_queue_minutes"]
                            for control, paid in paired)
        price_rows.append({
            "wtp_mean_cny": willingness, "price_cny": price,
            "buyers_per_day": total_buyers / days,
            "gross_cny_per_day": total_buyers * price / days,
            "buyer_minutes_saved": buyer_saved / total_buyers if total_buyers else None,
            "regular_extra_minutes": regular_extra / (days * 1750 - total_buyers),
            "system_extra_minutes": (regular_extra - buyer_saved) / (days * 1750),
            "closing_queue_change": mean(
                sum(s["still_queued_at_close"] for s in paid["stations"].values())
                - sum(s["still_queued_at_close"] for s in control["stations"].values())
                for control, paid in paired),
        })
    return {"root_seed": seed, "days_per_case": days, "express": express_rows, "priority": price_rows}


def main() -> None:
    """Write the experiment summaries to a JSON file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=8)
    parser.add_argument("--seed", type=int, help="Replay a previous experiment seed")
    parser.add_argument("--output", type=Path, default=Path("alternative-results.json"))
    args = parser.parse_args()
    operations = Operations(**json.loads(Path("configs/gondola_a.json").read_text()))
    demand = json.loads(Path("configs/demand/songhua_lake.json").read_text())
    args.output.write_text(json.dumps(compare_alternatives(operations, demand, args.days, seed=args.seed),
                                     indent=2) + "\n")


if __name__ == "__main__":
    main()
