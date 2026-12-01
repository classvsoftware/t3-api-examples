#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Change the growth phase of plants listed in a CSV file, such as vegetative to flowering.

Changes Metrc data: each row moves one plant into a new growth phase, and
optionally a new location or tag. Every row is checked against your current
data first, and nothing is sent to Metrc until you confirm. Try it with
--sandbox first.

Input CSV, one row per plant. location and newTag may be left blank to keep
the plant where it is and keep its tag:

    label,growthPhase,location,newTag
    1A4FF0200000029000000123,Flowering,Flower Room 2,

If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run cultivation/change-growth-phase-from-csv.py --sandbox
    uv run cultivation/change-growth-phase-from-csv.py --input phases.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

import t3api_utils as t3

ENDPOINT = "/v2/plants/changegrowthphase"
COLUMNS = {"label", "growthPhase", "location", "newTag"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of changes (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_changes(path: Path) -> list[t3.Row]:
    """Read the CSV and stop if it's missing a column."""
    changes = t3.read_rows(path)
    missing = COLUMNS - set(changes[0]) if changes else COLUMNS
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")
    # Strip spaces from every value, keeping each row's line number.
    return [
        t3.Row({k: (v or "").strip() for k, v in row.items()}, line=row.line) for row in changes
    ]


def main() -> None:
    args = parse_args()
    changes = read_changes(args.input or t3.pick_file(title="CSV of growth phase changes"))

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The route's own lists: plants that can change phase, and (only if needed) unused tags.
        plants = client.collect(
            f"{ENDPOINT}/source-plants", license=license, mask=["id", "label", "growthPhaseName"]
        )
        plants_by_label = {p["label"]: p for p in plants}
        tag_ids = {}
        if any(c["newTag"] for c in changes):
            tags = client.collect(f"{ENDPOINT}/source-tags", license=license, mask=["id", "label"])
            tag_ids = {t["label"]: t["id"] for t in tags}

        # Each current phase has its own inputs, listing the phases it can move to.
        inputs = {}
        for phase in {p["growthPhaseName"] for p in plants}:
            inputs[phase] = client.get(f"{ENDPOINT}/inputs/{phase.lower()}", license=license)

        rows, problems = [], []
        for change in changes:
            plant = plants_by_label.get(change["label"])
            if plant is None:
                problems.append(
                    f"line {change.line}: no plant {change['label']} can change growth phase"
                )
                continue
            options = inputs[plant["growthPhaseName"]]
            phases = {p["display"] for p in options["growthPhases"]} - {plant["growthPhaseName"]}
            locations = {loc["name"]: loc["id"] for loc in options["locations"] or []}
            if change["growthPhase"] not in phases:
                problems.append(
                    f"line {change.line}: growthPhase must be one of {', '.join(sorted(phases))}"
                )
            if change["location"] and change["location"] not in locations:
                problems.append(f"line {change.line}: no location named {change['location']!r}")
            if change["newTag"] and change["newTag"] not in tag_ids:
                problems.append(f"line {change.line}: tag {change['newTag']} isn't available")
            rows.append(
                {
                    "id": plant["id"],
                    "growthPhase": change["growthPhase"],
                    "growthDate": date.today().isoformat(),
                    "newLocationId": locations.get(change["location"]),  # None keeps the location
                    "newTagId": tag_ids.get(change["newTag"]),  # None keeps the tag
                }
            )
        if problems:
            sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/growth-phase-results__{license}__{stamp}.csv",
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
