"""Build a provisional skier-demand preset from OpenSkiData downhill runs."""

import argparse
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

LEVEL = {
    "novice": "beginner", "easy": "beginner", "intermediate": "intermediate",
    "advanced": "advanced", "expert": "advanced", "freeride": "advanced",
}
ARRIVAL_WEIGHTS = (10, 22, 24, 16, 12, 8, 5, 3)


def line_length(coordinates: list[list[float]]) -> float:
    """Return horizontal polyline length in meters using the haversine formula."""
    total = 0.0
    for first, second in zip(coordinates, coordinates[1:]):
        lon1, lat1 = map(radians, first[:2])
        lon2, lat2 = map(radians, second[:2])
        h = sin((lat2 - lat1) / 2)**2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2)**2
        total += 12_742_000 * asin(sqrt(min(1.0, h)))
    return total


def build_preset(path: Path, resort: str, visitors: int) -> dict:
    """Read the local OpenSkiData export and estimate a default demand scenario."""
    lengths = dict.fromkeys(("beginner", "intermediate", "advanced", "unknown"), 0.0)
    matches = {}
    with path.open(encoding="utf-8") as source:
        # The official export puts each feature on a single line.
        for row in source:
            if resort.casefold() not in row.casefold():
                continue
            feature = json.loads(row.strip().rstrip(","))
            props = feature["properties"]
            geometry = feature.get("geometry") or {}
            if "downhill" not in (props.get("uses") or []):
                continue
            for area in props.get("skiAreas") or []:
                info = area["properties"]
                if (info.get("name") or "").casefold() != resort.casefold():
                    continue
                totals = matches.setdefault(info["id"], lengths.copy())
                level = LEVEL.get(props.get("difficulty"), "unknown")
                if geometry.get("type") == "LineString":
                    totals[level] += line_length(geometry["coordinates"])
                elif geometry.get("type") == "MultiLineString":
                    totals[level] += sum(map(line_length, geometry["coordinates"]))
                break
    if len(matches) != 1:
        raise ValueError(f"Expected one resort named {resort!r}; found {len(matches)}.")
    lengths = next(iter(matches.values()))
    known = sum(value for key, value in lengths.items() if key != "unknown")
    if known <= 0:
        raise ValueError("This resort has no classified downhill line length.")
    return {
        "resort": resort,
        "downhill_length_m": {key: round(value, 1) for key, value in lengths.items()},
        "skill_probabilities": {key: value / known for key, value in lengths.items() if key != "unknown"},
        "daily_visitors": visitors,
        "hourly_arrival_probabilities": [weight / 100 for weight in ARRIVAL_WEIGHTS],
        "assumptions": "Skill mix proxies classified trail length. Visitor count and hourly weights are scenario inputs.",
    }


def main() -> None:
    """Print or save a reusable scenario as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resort")
    parser.add_argument("--runs", type=Path, default=Path("data/geojson/runs.geojson"))
    parser.add_argument("--visitors", type=int, default=500)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.visitors < 1:
        parser.error("--visitors must be positive")
    try:
        result = json.dumps(build_preset(args.runs, args.resort, args.visitors), indent=2) + "\n"
        if args.output:
            args.output.write_text(result, encoding="utf-8")
        else:
            print(result, end="")
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
