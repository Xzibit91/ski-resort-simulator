"""Load and display the configured ski resort network."""
import argparse
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Trail:
    """Represent a downhill connection between two stations."""

    name: str
    start: str
    end: str


@dataclass(frozen=True)
class Lift:
    """Represent one lift and its ordered stops."""

    name: str
    stops: tuple[str, ...]


@dataclass(frozen=True)
class Resort:
    """Store the stations and connections in a resort layout."""

    stations: tuple[str, ...]
    trails: tuple[Trail, ...]
    lifts: tuple[Lift, ...]

    @classmethod
    def load(cls, path: Path) -> "Resort":
        """Read a JSON layout and verify its station references."""
        data = json.loads(path.read_text(encoding="utf-8"))
        stations = tuple(data["stations"])
        known = set(stations)
        if not known or len(known) != len(stations):
            raise ValueError("Station names must be unique, and at least one is required.")
        trails = tuple(Trail(**trail) for trail in data["trails"])
        lifts = tuple(Lift(lift["name"], tuple(lift["stops"])) for lift in data["lifts"])
        for trail in trails:
            if trail.start == trail.end or {trail.start, trail.end} - known:
                raise ValueError(f"Invalid endpoints for trail {trail.name}.")
        for lift in lifts:
            if len(set(lift.stops)) != len(lift.stops) or len(lift.stops) < 2 or set(lift.stops) - known:
                raise ValueError(f"Invalid station sequence for lift {lift.name}.")
        return cls(stations, trails, lifts)

    def describe(self) -> str:
        """Return a console summary of the directed network."""
        lines = [f"Stations: {', '.join(self.stations)}"]
        lines.extend(f"Lift {lift.name}: {' -> '.join(lift.stops)}" for lift in self.lifts)
        lines.extend(f"Trail {trail.name}: {trail.start} -> {trail.end}" for trail in self.trails)
        return "\n".join(lines)


def main() -> None:
    """Display the layout selected on the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="Path to a resort layout JSON file")
    args = parser.parse_args()
    try:
        resort = Resort.load(args.layout)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(resort.describe())


if __name__ == "__main__":
    main()
