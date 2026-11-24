#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Move plants to new locations, listed in a CSV file.

Changes Metrc data: each row moves one vegetative or flowering plant. Every
row is checked against your current data first, and nothing is sent to Metrc
until you confirm. Try it with --sandbox first.

Input CSV, one row per plant:

    label,location
    1A4FF0200000029000000123,Flower Room 2

If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run cultivation/move-plants-from-csv.py --sandbox
    uv run cultivation/move-plants-from-csv.py --input moves.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/plants/change-locations"
COLUMNS = {"label", "location"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of moves (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_moves(path: Path) -> list[dict[str, Any]]:
    """Read the CSV and stop if it's missing a column."""
    moves = t3.read_rows(path)
    missing = COLUMNS - set(moves[0]) if moves else COLUMNS
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")
    return moves


def build_rows(
    moves: list[dict[str, Any]], plant_ids: dict[str, int], location_ids: dict[str, int]
) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops if any label or location is unknown."""
    today = date.today().isoformat()
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for line, move in enumerate(moves, start=2):  # line 1 is the header
        label, location = move["label"].strip(), move["location"].strip()
        missing = []
        if label not in plant_ids:
            missing.append(f"no vegetative or flowering plant {label}")
        if location not in location_ids:
            missing.append(f"no location named {location!r}")
        if missing:
            problems.append(f"line {line}: {'; '.join(missing)}")
            continue
        rows.append(
            {"id": plant_ids[label], "locationId": location_ids[location], "actualDate": today}
        )
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    moves = read_moves(args.input or t3.pick_file(title="CSV of plant moves"))

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # This route has no source-plants list, so load the plants that can move:
        # vegetative and flowering. Its inputs hold the location IDs.
        plants = client.collect("METRC_VEGETATIVE_PLANTS", license=license, mask=["id", "label"])
        plants += client.collect("METRC_FLOWERING_PLANTS", license=license, mask=["id", "label"])
        locations = client.get(f"{ENDPOINT}/inputs", license=license)["locations"]
        rows = build_rows(
            moves,
            plant_ids={p["label"]: p["id"] for p in plants},
            location_ids={loc["name"]: loc["id"] for loc in locations},
        )

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/move-plants-results__{license}__{stamp}.csv",
        )

    print(result.summary())
    if not result.ok:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
