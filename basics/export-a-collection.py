#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Load every row of a collection and save it to CSV.

Read-only: nothing is sent to Metrc.

A collection is any T3 endpoint that returns a paged list: active packages,
items, strains, transfers, sales receipts and about 180 more. collect() loads
every page in parallel and returns one list of plain dicts. to_csv() turns
nested fields such as item.name into their own columns.

Find collection IDs with `t3api endpoints --kind collection`, or pass a path
such as /v2/items instead of an ID.

Usage:
    uv run basics/export-a-collection.py
    uv run basics/export-a-collection.py --endpoint METRC_ACTIVE_ITEMS --license LIC-00001
"""

import argparse
import sys

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-e", "--endpoint", default="METRC_ACTIVE_PACKAGES", help="collection ID or path"
    )
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        rows = client.collect(args.endpoint, license=license)

    if not rows:
        print(f"{args.endpoint} returned no rows for {license}.")
        return
    print(f"Loaded {len(rows):,} rows from {args.endpoint}, each with {len(rows[0])} fields.")
    print(f"Saved to {t3.to_csv(rows, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
