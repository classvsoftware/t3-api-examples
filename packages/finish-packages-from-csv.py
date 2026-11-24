#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Finish empty packages, listed in a CSV file.

Changes Metrc data: each row finishes one active package. Every row is checked
against your current data first, and nothing is sent to Metrc until you confirm.

Metrc finishes only packages whose quantity is zero, so the script stops on any
row whose package still has quantity left. Adjust those to zero first with
adjust-packages-from-csv.py.

Finished packages leave the active list, so a re-run stops on rows that already
went through. If a run stops partway, remove the rows the results file in
output/ marks submitted, then re-run.

Input CSV, one row per package. date is optional and defaults to today:

    label,date
    1A4FF0300000029000000123,

Usage:
    uv run packages/finish-packages-from-csv.py
    uv run packages/finish-packages-from-csv.py --input finish.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/packages/finish"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of packages (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def is_date(text: str) -> bool:
    try:
        return bool(date.fromisoformat(text))
    except ValueError:
        return False


def build_rows(
    lines: list[dict[str, Any]], packages: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops if any package is missing or not empty."""
    today = date.today().isoformat()
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    seen: set[str] = set()
    for line, entry in enumerate(lines, start=2):  # line 1 is the header
        label = entry["label"].strip()
        when = (entry.get("date") or "").strip() or today
        package = packages.get(label)
        if package is None:
            problems.append(f"line {line}: no active package {label}")
        elif label in seen:
            problems.append(f"line {line}: {label} is listed twice")
        elif package["quantity"]:
            left = f"{package['quantity']:g} {package['unitOfMeasureAbbreviation']}"
            problems.append(f"line {line}: {label} still has {left}")
        elif not is_date(when):
            problems.append(f"line {line}: date {when!r} isn't YYYY-MM-DD")
        else:
            rows.append({"id": package["id"], "actualDate": when})
        seen.add(label)
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of packages to finish")
    lines = t3.read_rows(path)
    if not lines or "label" not in lines[0]:
        sys.exit(f"{path} needs a label column.")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        packages = client.collect(
            "METRC_ACTIVE_PACKAGES",
            license=license,
            mask=["id", "label", "quantity", "unitOfMeasureAbbreviation"],
        )
        rows = build_rows(lines, {p["label"]: p for p in packages})

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/finish-packages-results__{license}__{stamp}.csv",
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
