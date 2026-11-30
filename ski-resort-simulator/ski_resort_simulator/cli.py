"""Display a resort layout from the command line."""
import argparse
from pathlib import Path

from .layout import Resort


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
