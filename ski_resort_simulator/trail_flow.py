"""Estimate downhill flow through a configured directed acyclic trail network."""

import argparse
from collections import defaultdict
from graphlib import TopologicalSorter
import json
from math import isfinite, isclose
from pathlib import Path
from random import Random


def prepare_network(layout: dict, preferences: dict) -> tuple:
    """Validate the downhill graph and index outgoing branches."""
    nodes = layout["nodes"]
    terminals = set(layout["return_nodes"])
    if len(set(nodes)) != len(nodes) or not terminals <= set(nodes):
        raise ValueError("Node IDs must be unique and all entry and return nodes must exist.")
    graph = TopologicalSorter({node: [] for node in nodes})
    outbound = defaultdict(list)
    trails = {}
    for trail in layout["trails"]:
        start, end, name = trail["start"], trail["end"], trail["id"]
        if start not in nodes or end not in nodes or start in terminals or name in trails:
            raise ValueError(f"Invalid endpoints or duplicate ID for trail {name!r}.")
        graph.add(end, start)
        outbound[start].append(trail)
        trails[name] = 0.0

    if any(not isfinite(weight) or weight < 0 for weights in preferences.values()
           for weight in weights.values()):
        raise ValueError("Trail preference weights must be finite and nonnegative.")

    return tuple(graph.static_order()), outbound, trails


def branch_options(branches: list, weights: dict) -> tuple[list, list]:
    """Find eligible branches, allowing a route ID to override its class weight."""
    options = [(route, weights.get(route["id"], weights.get(route["difficulty"], 0)))
               for route in branches]
    eligible = [(route, weight) for route, weight in options if weight > 0]
    return ([route for route, _ in eligible], [weight for _, weight in eligible])


def returnable_branches(order: tuple, outbound: dict, terminals: set, weights: dict) -> dict:
    """Keep only eligible branches leading to a reachable queue terminal."""
    reachable = set(terminals)
    result = {}
    for node in reversed(order):
        options, _ = branch_options(outbound.get(node, []), weights)
        result[node] = [route for route in options if route["end"] in reachable]
        if result[node]:
            reachable.add(node)
    return result


def sample_route(outbound: dict, start: str, weights: dict, rng: Random):
    """Yield one sampled branch, then sample again upon reaching its end node."""
    node = start
    while True:
        routes, probabilities = branch_options(outbound.get(node, []), weights)
        if not routes:
            return
        route = rng.choices(routes, weights=probabilities)[0]
        yield route
        node = route["end"]


def expected_flow(
    layout: dict, entries: dict[str, dict[str, float]], preferences: dict[str, dict[str, float]]
) -> dict:
    """Propagate expected trips by skill. Missing or zero weights exclude a trail.

    Entries map each starting node to counts by skill. Terminal nodes collect
    returns. Skiers with no eligible exit at other nodes are reported as blocked.
    """
    order, outbound, trails = prepare_network(layout, preferences)
    nodes = layout["nodes"]
    terminals = set(layout["return_nodes"])
    if not entries.keys() <= set(nodes):
        raise ValueError("All entry nodes must exist.")

    visits = {node: defaultdict(float) for node in nodes}
    for node, counts in entries.items():
        for skill, amount in counts.items():
            if skill not in preferences or not isfinite(amount) or amount < 0:
                raise ValueError(f"Invalid entrance count or unconfigured skill {skill!r}.")
            visits[node][skill] = amount

    blocked = defaultdict(float)
    for node in order:
        if node in terminals:
            continue
        for skill, amount in visits[node].items():
            branches, weights = branch_options(outbound[node], preferences[skill])
            total = sum(weights)
            if not total:
                blocked[node] += amount
                continue
            for trail, weight in zip(branches, weights):
                if weight:
                    flow = amount * (weight / total)
                    trails[trail["id"]] += flow
                    visits[trail["end"]][skill] += flow

    node_totals = {node: sum(counts.values()) for node, counts in visits.items()}
    returns = {node: node_totals[node] for node in layout["return_nodes"]}
    total_entered = sum(sum(counts.values()) for counts in entries.values())
    if not isclose(sum(returns.values()) + sum(blocked.values()), total_entered, abs_tol=1e-9):
        raise RuntimeError("Flow was not conserved.")
    return {
        "entered": total_entered,
        "node_visits": node_totals,
        "node_visits_by_skill": {node: dict(counts) for node, counts in visits.items()},
        "trail_visits": trails,
        "returns": returns,
        "return_shares": {node: amount / total_entered if total_entered else None
                          for node, amount in returns.items()},
        "blocked": dict(blocked),
    }


def main() -> None:
    """Read a JSON scenario and print expected flow as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    args = parser.parse_args()
    try:
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        result = expected_flow(scenario["layout"], scenario["entries"], scenario["preferences"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
