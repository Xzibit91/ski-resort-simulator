"""Display a resort layout from the command line."""
import argparse
from pathlib import Path

from .layout import Resort
from .map import render_map


def main() -> None:
    """Display the layout selected on the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="Path to a resort layout JSON file")
    parser.add_argument("--map", type=Path, help="Save a directional SVG map")
    args = parser.parse_args()
    try:
        resort = Resort.load(args.layout)
        if args.map is not None:
            args.map.write_text(render_map(resort), encoding="utf-8")
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(resort.describe())
    if args.map is not None:
        print(f"Map saved to {args.map}")
