"""Single-day discrete-event baseline for a through-running three-stop gondola."""

import argparse
from collections import Counter, deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
import json
from math import ceil
from pathlib import Path
from random import Random


@dataclass(frozen=True)
class Operations:
    """Cabin settings and assumed skier behavior. All times are in minutes."""

    capacity: int
    headway: float
    base_to_middle: float
    middle_to_summit: float
    max_runs: int
    lower_only: dict[str, float]
    return_to_middle: dict[str, float]
    upper_minutes: tuple[float, float]
    lower_minutes: tuple[float, float]
    comfort_profile: dict | None = None


@dataclass(frozen=True)
class Skier:
    """One skier with a sampled skill level and completed run count."""

    skill: str
    runs: int = 0


def middle_boarding_capacity(capacity: int, occupancy: int, alighting: int) -> int:
    """Return the number of seats available after middle-station unloading."""
    return capacity - occupancy + alighting


def comfort_weights(wait_minutes: float, profile: dict) -> list[float]:
    """Interpolate between the configurable wait and cabin-load anchors."""
    anchors = profile["wait_minutes"]
    probabilities = profile["probabilities"]
    for index, upper in enumerate(anchors[1:]):
        lower = anchors[index]
        if wait_minutes <= upper:
            share = max(0.0, (wait_minutes - lower) / (upper - lower))
            return [start + share * (end - start)
                    for start, end in zip(probabilities[index], probabilities[index + 1])]
    return probabilities[-1]


def simulate_day(operations: Operations, demand: dict, seed: int = 597) -> dict:
    """Simulate FIFO boarding and repeat ski loops until closing."""
    rng = Random(seed)
    comfort_rng = Random(f"{seed}:comfort")
    weights = demand["hourly_arrival_probabilities"]
    closing = demand.get("closing_minute", 60 * len(weights))
    arrival_cutoff = demand.get("arrival_cutoff_minute", closing)
    if not 0 < arrival_cutoff <= closing:
        raise ValueError("Arrival cutoff must be positive and no later than closing.")
    # Bins describe shares of arrivals, including any partial final hour.
    weights = weights[:ceil(arrival_cutoff / 60)]
    if not weights or any(weight < 0 for weight in weights) or sum(weights) <= 0:
        raise ValueError("The open arrival bins must have positive total weight.")
    skills = demand["skill_probabilities"]
    queues = {"Base": deque(), "Middle": deque()}
    waits = {station: [] for station in queues}
    series = {station: [(0, 0)] for station in queues}
    events = []
    order = count()
    occupied = {station: 0 for station in queues}
    offered = {station: 0 for station in queues}
    completed_runs = 0
    recent_seats = {station: deque(maxlen=10) for station in queues}
    loads = {station: Counter() for station in queues}
    comfort_unfilled = dict.fromkeys(queues, 0)
    profile = operations.comfort_profile
    if profile is not None:
        targets = profile["targets"]
        anchors = profile["wait_minutes"]
        probabilities = profile["probabilities"]
        if (not targets or any(type(target) is not int or not 1 <= target <= operations.capacity
                               for target in targets)
                or not anchors or anchors[0] < 0
                or any(a >= b for a, b in zip(anchors, anchors[1:]))
                or len(probabilities) != len(anchors)
                or any(len(row) != len(targets) or any(weight < 0 for weight in row)
                       or abs(sum(row) - 1) > 1e-9 for row in probabilities)):
            raise ValueError("Invalid comfort profile targets or probability anchors.")

    def schedule(time: float, kind: str, payload: object = None) -> None:
        """Add an event if it occurs during opening hours."""
        if time < closing:
            heappush(events, (time, next(order), kind, payload))

    def enqueue(time: float, station: str, skier: Skier) -> None:
        """Record a skier joining the queue and update the plotted series."""
        queues[station].append((time, skier))
        series[station].append((time, len(queues[station])))

    def board(time: float, station: str, seats: int, onboard: int = 0) -> list[Skier]:
        """Board skiers in arrival order and record completed waits."""
        riders = []
        queue_size = len(queues[station])
        if profile is not None:
            history = recent_seats[station]
            average_seats = sum(history) / len(history) if history else seats
            estimated_wait = operations.headway * queue_size / max(1, average_seats)
            if queue_size and seats:
                target = comfort_rng.choices(targets, comfort_weights(estimated_wait, profile))[0]
                allowed = min(seats, max(0, target - onboard))
                comfort_unfilled[station] += min(seats, queue_size) - min(allowed, queue_size)
                seats = allowed
        for _ in range(min(seats, queue_size)):
            joined, skier = queues[station].popleft()
            waits[station].append(time - joined)
            riders.append(skier)
        recent_seats[station].append(len(riders))
        loads[station][onboard + len(riders)] += 1
        series[station].append((time, len(queues[station])))
        return riders

    if min(operations.capacity, operations.headway, operations.max_runs,
           operations.base_to_middle, operations.middle_to_summit) <= 0:
        raise ValueError("Capacity, timings, and run limit must be positive.")
    for _ in range(demand["daily_visitors"]):
        hour = rng.choices(range(len(weights)), weights=weights)[0]
        skill = rng.choices(list(skills), weights=list(skills.values()))[0]
        schedule(rng.uniform(60 * hour, min(60 * (hour + 1), arrival_cutoff)),
                 "Base", Skier(skill))
    for index in range(ceil(closing / operations.headway)):
        schedule(index * operations.headway, "depart")

    while events:
        time, _, kind, payload = heappop(events)
        if kind in queues:
            enqueue(time, kind, payload)
        elif kind == "ski_finish":
            station, skier = payload
            completed_runs += 1
            if skier.runs + 1 < operations.max_runs:
                enqueue(time, station, Skier(skier.skill, skier.runs + 1))
        elif kind == "depart":
            riders = board(time, "Base", operations.capacity)
            occupied["Base"] += len(riders)
            offered["Base"] += operations.capacity
            schedule(time + operations.base_to_middle, "mid_cabin", riders)
        elif kind == "mid_cabin":
            through = []
            for skier in payload:
                if rng.random() < operations.lower_only[skier.skill]:
                    schedule(time + rng.uniform(*operations.lower_minutes),
                             "ski_finish", ("Base", skier))
                else:
                    through.append(skier)
            free = middle_boarding_capacity(
                operations.capacity, len(payload), len(payload) - len(through))
            riders = through + board(time, "Middle", free, len(through))
            occupied["Middle"] += len(riders)
            offered["Middle"] += operations.capacity
            schedule(time + operations.middle_to_summit, "summit", riders)
        elif kind == "summit":
            for skier in payload:
                duration = rng.uniform(*operations.upper_minutes)
                station = "Middle"
                if rng.random() >= operations.return_to_middle[skier.skill]:
                    station = "Base"
                    duration += rng.uniform(*operations.lower_minutes)
                schedule(time + duration, "ski_finish", (station, skier))

    summary = {}
    for station, values in waits.items():
        ranked = sorted(values)
        series[station].append((closing, len(queues[station])))
        summary[station] = {
            "boardings": len(ranked),
            "cabin_load_counts": dict(sorted(loads[station].items())),
            "comfort_unfilled_seats_with_queue": comfort_unfilled[station],
            "p95_wait_min": ranked[ceil(.95 * len(ranked)) - 1] if ranked else None,
            "still_queued_at_close": len(queues[station]),
            "segment_utilization": occupied[station] / offered[station] if offered[station] else None,
        }
    return {"stations": summary, "queues": series, "completed_runs": completed_runs}


def main() -> None:
    """Run the baseline from the project's bundled configuration files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operations", type=Path, default=Path("configs/gondola_a.json"))
    parser.add_argument("--demand", type=Path, default=Path("configs/demand/songhua_lake.json"))
    parser.add_argument("--seed", type=int, default=597)
    args = parser.parse_args()
    result = simulate_day(Operations(**json.loads(args.operations.read_text())),
                          json.loads(args.demand.read_text()), args.seed)
    print(json.dumps(result["stations"], indent=2))
    print(f"Completed ski runs: {result['completed_runs']}")


if __name__ == "__main__":
    main()
