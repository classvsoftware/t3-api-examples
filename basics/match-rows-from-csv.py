#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Keep only the rows of a collection that match a CSV file, and save them.

Read-only: nothing is sent to Metrc.

t3.filter_rows() matches locally, on any columns, so it works where a Smart List
can't: several columns at once, or fields the server doesn't match on. Each CSV
column must be a field of the collection's rows. Dotted names such as
item.name reach nested fields. A row matches when every column's value is
equal, ignoring surrounding spaces. Results follow the CSV's order.

Input CSV, with columns named after the rows' fields:

    label
    1A4FF0300000029000000123

or, to match on two fields at once:

    item.name,locationName
    Blue Dream 3.5g,Sales Floor

Usage:
    uv run basics/match-rows-from-csv.py
    uv run basics/match-rows-from-csv.py --input wanted.csv --license LIC-00001 --strict
"""

import argparse
import sys
from pathlib import Path

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV to match (asks if left out)")
    parser.add_argument(
        "-e", "--endpoint", default="METRC_ACTIVE_PACKAGES", help="collection ID or path"
    )
    parser.add_argument("--strict", action="store_true", help="stop if any CSV row matches nothing")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV to match")
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        rows = client.collect(args.endpoint, license=license)

    # "warn" logs CSV rows that matched nothing and carries on; "error" stops instead.
    try:
        matches = t3.filter_rows(rows, path, on_unmatched="error" if args.strict else "warn")
    except ValueError as exc:
        sys.exit(f"Error: {exc}")

    print(f"{len(matches):,} of {len(rows):,} rows from {args.endpoint} match {path.name}.")
    if matches:
        print(f"Saved to {t3.to_csv(matches, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
