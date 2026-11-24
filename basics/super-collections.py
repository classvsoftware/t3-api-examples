#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Load packages with their lab results and source harvests attached, in one pass.

Read-only: nothing is sent to Metrc.

A super collection (IDs ending in SUPER..., paths ending in /super) returns the
same rows as the plain collection, plus related records you ask for with
include=. That's one request per page instead of one per row. Each super
collection allows its own include values; this script prints them.

The rows are saved as JSON, because the attached records are lists that don't
fit a CSV column.

Usage:
    uv run basics/super-collections.py
    uv run basics/super-collections.py --license LIC-00001 --include labResults --include history
"""

import argparse
import sys

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_SUPERPACKAGES"
DEFAULT_INCLUDE = ["labResults", "sourceHarvests"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "--include",
        action="append",
        help=f"related data to attach; repeat (default: {DEFAULT_INCLUDE})",
    )
    parser.add_argument("-o", "--output", default="output/", help="JSON file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    include = args.include or DEFAULT_INCLUDE
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        allowed = client.spec.endpoint(ENDPOINT, kind="collection").param("include").choices
        print(f"{ENDPOINT} can include: {', '.join(allowed)}")
        license = args.license or client.license or client.pick_license()
        # Super collections allow at most 50 rows per page; collect() asks for 100 by default.
        packages = client.collect(ENDPOINT, license=license, include=include, page_size=50)

    if not packages:
        print(f"No active packages for {license}.")
        return
    print(f"Loaded {len(packages):,} packages with {', '.join(include)}.")
    for name in include:
        # Each included value arrives as a list on the row, under the same name.
        with_any = sum(1 for p in packages if p.get(name))
        total = sum(len(p.get(name) or []) for p in packages)
        print(f"  {name}: {total:,} records across {with_any:,} packages")
    print(f"Saved to {t3.to_json(packages, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
