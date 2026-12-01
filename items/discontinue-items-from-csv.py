#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Discontinue the items named in a CSV file.

Changes Metrc data: each matched item is discontinued. Every name is matched
against your active items first, and nothing is sent to Metrc until you confirm.
If any name doesn't match an active item exactly, the script stops before
sending anything. Discontinued items drop out of the active list, so running the
script again after a partial failure stops on the names already done; remove
those lines first.

Input CSV, one row per item:

    name
    OG Kush 1g Preroll

Usage:
    uv run items/discontinue-items-from-csv.py
    uv run items/discontinue-items-from-csv.py --input items.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3

ENDPOINT = "/v2/items/discontinue"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of item names (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of items to discontinue")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        items = client.collect("METRC_ACTIVE_ITEMS", license=license, mask=["id", "name"])

        # filter_rows() matches each CSV line to the items whose name equals it.
        # on_unmatched="error" stops on a typo instead of skipping the line.
        try:
            matches = t3.filter_rows(items, path, columns=["name"], on_unmatched="error")
        except ValueError as exc:
            sys.exit(f"{path}: {exc}")

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            [{"id": item["id"]} for item in matches],
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/discontinue-items-results__{license}__{stamp}.csv",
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
