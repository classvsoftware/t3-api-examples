#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Create strains listed in a CSV file.

Changes Metrc data: each row creates one strain. Every row is checked against
your current strains first, and nothing is sent to Metrc until you confirm.
Strains that already exist are skipped, so it's safe to run the same file again.

Input CSV, one row per strain. Levels and percentages are numbers.
testingStatus is None, InHouse or ThirdParty, and defaults to None:

    name,thcLevel,cbdLevel,indicaPercentage,sativaPercentage,testingStatus
    Blue Dream,0.21,0.01,40,60,None

Usage:
    uv run items/create-strains-from-csv.py
    uv run items/create-strains-from-csv.py --input strains.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/strains/create"
NUMBERS = ["thcLevel", "cbdLevel", "indicaPercentage", "sativaPercentage"]
TESTING_STATUSES = {"None", "InHouse", "ThirdParty"}  # the spec's enum for testingStatus


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of strains (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def build_rows(strains: list[dict[str, Any]], existing: set[str]) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies, skipping existing strains. Stops on bad values."""
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    seen: set[str] = set()
    for line, strain in enumerate(strains, start=2):  # line 1 is the header
        name = strain["name"].strip()
        status = (strain.get("testingStatus") or "").strip() or "None"
        issues = []
        if not name:
            issues.append("name is blank")
        elif name in existing:
            print(f"Skipping line {line}: {name!r} already exists.")
            continue
        elif name in seen:
            issues.append(f"{name!r} appears twice")
        seen.add(name)
        body: dict[str, Any] = {"name": name, "testingStatus": status}
        for column in NUMBERS:
            try:
                body[column] = float(strain[column])
            except ValueError:
                issues.append(f"{column} {strain[column]!r} isn't a number")
        if status not in TESTING_STATUSES:
            issues.append(f"testingStatus must be one of {', '.join(sorted(TESTING_STATUSES))}")
        if issues:
            problems.append(f"line {line}: {'; '.join(issues)}")
        else:
            rows.append(body)
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of strains")
    strains = t3.read_rows(path)
    missing = {"name", *NUMBERS} - set(strains[0]) if strains else {"name", *NUMBERS}
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        existing = client.collect("METRC_ACTIVE_STRAINS", license=license, mask=["name"])
        rows = build_rows(strains, {s["name"] for s in existing})
        if not rows:
            print("Every strain in the file already exists. Nothing to create.")
            return

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/create-strains-results__{license}__{stamp}.csv",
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
