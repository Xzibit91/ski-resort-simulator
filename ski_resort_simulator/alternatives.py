"""Explore express scheduling and paid Base boarding on matched busy days."""

import argparse
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
from random import Random
from statistics import mean

from .baseline import Operations, simulate_day
from .experiments import OPENING_SURGE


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
    for interval in (0, 2, 3, 4, 5):
        runs = [simulate_day(replace(operations, express_after=interval), demand, day_rng)
                for day_rng in day_rngs]
        express_rows.append({
            "headway_s": operations.headway * 60, "ordinary_between_express": interval,
            "base_p95": mean(r["stations"]["Base"]["p95_wait_min"] for r in runs),
            "middle_p95": mean(r["stations"]["Middle"]["p95_wait_min"] for r in runs),
            "mean_queue_min_per_skier": mean(r["queue_minutes"] / 1750 for r in runs),
            "queued_at_close": mean(sum(s["still_queued_at_close"]
                                        for s in r["stations"].values()) for r in runs),
        })
    # Keep the full price sensitivity at 1,750 and use the same central
    # willingness assumption for comparisons across demand levels.
    prices = (30, 60, 90, 120, 150)
    cases = [(1750, willingness, price) for willingness, price in product((40, 70, 110), prices)]
    cases.extend((visitors, 70, price) for visitors, price in product((2500, 3500), prices))
    for visitors, willingness, price in cases:
        priority_demand = dict(demand, daily_visitors=visitors, hourly_arrival_probabilities=OPENING_SURGE)
        settings = replace(operations, willingness_mean=willingness,
                           priority_price=price)
        paired = [(simulate_day(settings, priority_demand, day_rng),
                   simulate_day(replace(settings, priority_seats=1), priority_demand, day_rng))
                  for day_rng in day_rngs]
        total_buyers = sum(paid["priority_buyers"] for _, paid in paired)
        buyer_saved = sum(control["willing_queue_minutes"] - paid["willing_queue_minutes"]
                          for control, paid in paired)
        regular_extra = sum(paid["other_queue_minutes"] - control["other_queue_minutes"]
                            for control, paid in paired)
        opening_changes = {}
        for group in ("willing", "other"):
            count = sum(control["opening_base"][group]["count"] for control, _ in paired)
            change = sum(paid["opening_base"][group]["wait_minutes"]
                         - control["opening_base"][group]["wait_minutes"] for control, paid in paired)
            opening_changes[group] = change / count if count else None
        price_rows.append({
            "initial_a_demand": visitors,
            "base_control_p95": mean(control["stations"]["Base"]["p95_wait_min"] for control, _ in paired),
            "opening_buyer_minutes_saved": (
                -opening_changes["willing"] if opening_changes["willing"] is not None else None
            ),
            "opening_regular_extra_minutes": opening_changes["other"],
            "wtp_mean_cny": willingness, "price_cny": price,
            "buyers_per_day": total_buyers / days,
            "gross_cny_per_day": total_buyers * price / days,
            "buyer_minutes_saved": buyer_saved / total_buyers if total_buyers else None,
            "regular_extra_minutes": regular_extra / (days * visitors - total_buyers),
            "system_extra_minutes": (regular_extra - buyer_saved) / (days * visitors),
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
