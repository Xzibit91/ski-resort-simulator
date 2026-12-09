"""Single-day discrete-event baseline for a through-running three-stop gondola."""

import argparse
from collections import Counter, deque
from dataclasses import dataclass, replace
from hashlib import sha256
from heapq import heappop, heappush
from itertools import count
import json
from math import ceil
from pathlib import Path
from random import Random

from .trail_flow import prepare_network, returnable_branches, sample_route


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
    reservation: str = "none"
    reserved_seats: int = 0
    route_response: float = 0.0
    express_after: int = 0
    priority_price: float = 0.0
    priority_seats: int = 0
    willingness_mean: float = 70.0


@dataclass(frozen=True)
class Skier:
    """One skier with a sampled skill level and completed run count."""

    skill: str
    runs: int = 0
    rider_id: int = 0
    priority_eligible: bool = False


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


def simulate_day(operations: Operations, demand: dict, seed: int | Random | None = None, *, route_network: dict | None = None) -> dict:
    """Simulate a ski day with fresh randomness unless a seed or generator is supplied."""
    if seed is None:
        seed = Random()
    if isinstance(seed, Random):
        state = seed.getstate()
        rng = Random()
        rng.setstate(state)
        # Stable substreams keep each skier's behavior paired despite event reordering.
        seed = sha256(repr(state).encode()).hexdigest()
    else:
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
    express_departures = 0
    eligible_count = 0
    wait_by_group = Counter()
    opening_base_wait = Counter()
    opening_base_count = Counter()
    if (operations.express_after < 0 or operations.priority_price < 0
            or operations.willingness_mean <= 0
            or not 0 <= operations.priority_seats <= operations.capacity):
        raise ValueError("Invalid express interval or paid priority settings.")
    branch_visits = Counter()
    graph_returns = Counter()
    branch_minutes = Counter()
    graph = {}
    if route_network is not None:
        if operations.route_response:
            raise ValueError("Queue-responsive routing applies to the two-section model only.")
        preferences = route_network["preferences"]
        nodes, branches, _ = prepare_network(route_network, preferences)
        terminals = set(route_network["return_nodes"])
        if not terminals or not terminals <= set(queues) or "Summit" not in nodes:
            raise ValueError("A route network must start at Summit and return to Base or Middle.")
        graph = {skill: returnable_branches(nodes, branches, terminals, preferences[skill])
                 for skill in skills}
        if any(not eligible["Summit"] for eligible in graph.values()):
            raise ValueError("Every modeled skill needs a route from Summit to a return station.")
    reserved_in_transit = 0
    unused_reserved = 0
    reserved_total = 0
    slope_minutes = {"Upper": 0.0, "Lower": 0.0}
    if (operations.reservation not in {"none", "fixed", "dynamic"}
            or not 0 <= operations.reserved_seats < operations.capacity
            or not 0 <= operations.route_response <= 1):
        raise ValueError("Invalid reservation strategy, seat limit, or route response.")

    def ski_leg(slope: str, time: float, duration: float) -> None:
        """Count time spent on a slope before the simulation closes."""
        slope_minutes[slope] += max(0, min(duration, closing - time))

    def skier_random(skier: Skier, stage: str) -> Random:
        """Share behavior draws across policies for each skier and run."""
        return Random(f"{seed}:{skier.rider_id}:{skier.runs}:{stage}")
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

    def wants_middle(skier: Skier) -> bool:
        """Return the same middle-stop intent under all cabin policies."""
        return skier_random(skier, "alight").random() < operations.lower_only[skier.skill]

    def record_queue_wait(station: str, joined: float, waited: float, skier: Skier) -> None:
        group = skier.priority_eligible
        wait_by_group[group] += waited
        if station == "Base" and skier.runs == 0 and joined < 60:
            opening_base_wait[group] += waited
            opening_base_count[group] += 1

    def board(time: float, station: str, seats: int, onboard: int = 0,
              express: bool = False) -> list[Skier]:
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
        line = queues[station]
        if express or (station == "Base" and operations.priority_seats):
            selected = []
            priority = []
            if express:
                for position, (_, skier) in enumerate(line):
                    if len(selected) >= seats:
                        break
                    if not wants_middle(skier):
                        selected.append(position)
            elif seats and operations.priority_price > 0:
                quota = min(seats, operations.priority_seats)
                for position, (_, skier) in enumerate(line):
                    if skier.priority_eligible:
                        priority.append(position)
                        if len(priority) >= quota:
                            break
                selected = priority + [position for position in range(min(queue_size, seats))
                                       if position not in priority][:seats - len(priority)]
            indices = set(selected)
            chosen = [entry for i, entry in enumerate(line) if i in indices]
            queues[station] = deque(entry for i, entry in enumerate(line) if i not in indices)
        else:
            chosen = [line.popleft() for _ in range(min(seats, queue_size))]
        for joined, skier in chosen:
            waits[station].append(time - joined)
            record_queue_wait(station, joined, time - joined, skier)
            riders.append(skier)
        recent_seats[station].append(len(riders))
        loads[station][onboard + len(riders)] += 1
        series[station].append((time, len(queues[station])))
        return riders

    if min(operations.capacity, operations.headway, operations.max_runs,
           operations.base_to_middle, operations.middle_to_summit) <= 0:
        raise ValueError("Capacity, timings, and run limit must be positive.")
    for rider_id in range(demand["daily_visitors"]):
        hour = rng.choices(range(len(weights)), weights=weights)[0]
        skill = rng.choices(list(skills), weights=list(skills.values()))[0]
        willing = operations.priority_price > 0 and (
            Random(f"{seed}:purchase:{rider_id}").expovariate(1 / operations.willingness_mean)
            >= operations.priority_price
        )
        eligible_count += willing
        schedule(rng.uniform(60 * hour, min(60 * (hour + 1), arrival_cutoff)),
                 "Base", Skier(skill, rider_id=rider_id, priority_eligible=willing))
    for index in range(ceil(closing / operations.headway)):
        schedule(index * operations.headway, "depart", index)

    while events:
        time, _, kind, payload = heappop(events)
        if kind in queues:
            enqueue(time, kind, payload)
        elif kind == "ski_finish":
            station, skier = payload
            completed_runs += 1
            if skier.runs + 1 < operations.max_runs:
                enqueue(time, station, replace(skier, runs=skier.runs + 1))
        elif kind == "depart":
            reserve = 0
            express = bool(operations.express_after and
                           (payload + 1) % (operations.express_after + 1) == 0)
            if not express and time + operations.base_to_middle < closing:
                if operations.reservation == "fixed":
                    reserve = operations.reserved_seats
                elif operations.reservation == "dynamic":
                    reserve = min(operations.reserved_seats,
                                  max(0, len(queues["Middle"]) - reserved_in_transit))
            riders = board(time, "Base", operations.capacity - reserve, express=express)
            reserved_in_transit += reserve
            reserved_total += reserve
            occupied["Base"] += len(riders)
            offered["Base"] += operations.capacity
            express_departures += express
            schedule(time + operations.base_to_middle, "mid_cabin", (riders, reserve, express))
        elif kind == "mid_cabin":
            base_riders, reserve, express = payload
            if express:
                occupied["Middle"] += len(base_riders)
                offered["Middle"] += operations.capacity
                schedule(time + operations.middle_to_summit, "summit", base_riders)
                continue
            reserved_in_transit -= reserve
            through = []
            for skier in base_riders:
                behavior = skier_random(skier, "alight")
                if behavior.random() < operations.lower_only[skier.skill]:
                    duration = behavior.uniform(*operations.lower_minutes)
                    ski_leg("Lower", time, duration)
                    schedule(time + duration,
                             "ski_finish", ("Base", skier))
                else:
                    through.append(skier)
            free = middle_boarding_capacity(
                operations.capacity, len(base_riders), len(base_riders) - len(through))
            added = board(time, "Middle", free, len(through))
            # Count reserved seats as used only after other empty seats are used.
            unused_reserved += min(reserve, free - len(added))
            riders = through + added
            occupied["Middle"] += len(riders)
            offered["Middle"] += operations.capacity
            schedule(time + operations.middle_to_summit, "summit", riders)
        elif kind == "route_branch":
            skier, route = payload
            branch_visits[route["id"]] += 1
            duration = route["minutes"]
            branch_minutes[route["id"]] += min(duration, closing - time)
            next_time = time + duration
            if route["end"] in queues:
                schedule(next_time, "graph_return", (route["end"], skier))
            else:
                schedule(next_time, "route_junction", (skier, route["end"]))
        elif kind == "graph_return":
            station, skier = payload
            graph_returns[station] += 1
            schedule(time, "ski_finish", (station, skier))
        elif kind == "route_junction":
            skier, node = payload
            behavior = skier_random(skier, f"junction:{node}")
            branch = next(sample_route(graph[skier.skill], node, preferences[skier.skill], behavior))
            schedule(time, "route_branch", (skier, branch))
        elif kind == "summit":
            for skier in payload:
                if graph:
                    schedule(time, "route_junction", (skier, "Summit"))
                    continue
                behavior = skier_random(skier, "descent")
                duration = behavior.uniform(*operations.upper_minutes)
                ski_leg("Upper", time, duration)
                schedule(time + duration, "route_choice", skier)
        elif kind == "route_choice":
            skier = payload
            behavior = skier_random(skier, "return")
            lower = behavior.uniform(*operations.lower_minutes)
            probability = operations.return_to_middle[skier.skill]
            if operations.route_response:
                def queue_delay(station: str) -> float:
                    """Estimate boarding delay using recent departures."""
                    history = recent_seats[station]
                    seats = sum(history) / len(history) if history else operations.capacity
                    return operations.headway * len(queues[station]) / max(1, seats)

                advantage = lower + operations.base_to_middle + queue_delay("Base") - queue_delay("Middle")
                adjustment = max(-1, min(1, advantage / 10))
                probability = max(0, min(1, probability + operations.route_response * adjustment))
            if behavior.random() < probability:
                schedule(time, "ski_finish", ("Middle", skier))
            else:
                ski_leg("Lower", time, lower)
                schedule(time + lower, "ski_finish", ("Base", skier))

    summary = {}
    for station, values in waits.items():
        ranked = sorted(values)
        for joined, skier in queues[station]:
            record_queue_wait(station, joined, closing - joined, skier)
        series[station].append((closing, len(queues[station])))
        summary[station] = {
            "boardings": len(ranked),
            "cabin_load_counts": dict(sorted(loads[station].items())),
            "comfort_unfilled_seats_with_queue": comfort_unfilled[station],
            "p95_wait_min": ranked[ceil(.95 * len(ranked)) - 1] if ranked else None,
            "still_queued_at_close": len(queues[station]),
            "segment_utilization": occupied[station] / offered[station] if offered[station] else None,
        }
    return {"stations": summary, "queues": series, "completed_runs": completed_runs,
            "express_departures": express_departures,
            "priority_buyers": eligible_count if operations.priority_seats else 0,
            "queue_minutes": sum(wait_by_group.values()),
            "willing_queue_minutes": wait_by_group[True],
            "other_queue_minutes": wait_by_group[False],
            "willing_count": eligible_count,
            "opening_base": {
                label: {"count": opening_base_count[group], "wait_minutes": opening_base_wait[group]}
                for label, group in (("willing", True), ("other", False))
            },
            "unused_reserved_seats": unused_reserved, "reserved_seats": reserved_total,
            "branch_visits": dict(branch_visits), "graph_returns": dict(graph_returns),
            "average_skiers_on_branch": {name: minutes / closing for name, minutes in branch_minutes.items()},
            "average_skiers_on_slope": {name: minutes / closing
                                        for name, minutes in slope_minutes.items()}}


def main() -> None:
    """Run the baseline from the project's bundled configuration files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operations", type=Path, default=Path("configs/gondola_a.json"))
    parser.add_argument("--demand", type=Path, default=Path("configs/demand/songhua_lake.json"))
    parser.add_argument("--seed", type=int, help="Replay a day with a fixed seed")
    parser.add_argument("--route-network", type=Path, help="Sample downhill branches from a network JSON")
    args = parser.parse_args()
    result = simulate_day(Operations(**json.loads(args.operations.read_text())),
                          json.loads(args.demand.read_text()), args.seed,
                          route_network=json.loads(args.route_network.read_text()) if args.route_network else None)
    print(json.dumps(result["stations"], indent=2))
    print(f"Completed ski runs: {result['completed_runs']}")


if __name__ == "__main__":
    main()
