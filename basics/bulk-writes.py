#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Validate a file of request bodies against any Metrc write route with bulk().

Changes Metrc data: only with --submit, and only after every row passes
validation and you confirm. Without --submit, every row is a dry run.

bulk() is how every write script in this repository sends many rows. It sends
each row as a dry run, records a status per row, and with --submit asks before
sending the rows that passed. This script shows those mechanics on raw request
bodies, so you can see what a route accepts. Real jobs check their data first
and translate names to IDs, as packages/move-packages-from-csv.py does: a dry
run checks format only. --batch-size N sends N rows per request: fewer requests,
but one bad row fails every row in its batch.

Input: a JSON list of request bodies, one per object, as the route documents
them. CSV works too, but its values are sent as text. The sample file has one
valid strain and one with a missing field:

    [{"name": "Example Kush", "thcLevel": 20, "cbdLevel": 1, ...}, ...]

Usage:
    uv run basics/bulk-writes.py --input basics/bulk-writes.sample.json --sandbox
    uv run basics/bulk-writes.py -i bodies.json -e /v2/strains/create -l LIC-00001 --batch-size 25
    uv run basics/bulk-writes.py -i bodies.json -l LIC-00001 --submit
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="JSON or CSV of bodies (asks if left out)")
    parser.add_argument("-e", "--endpoint", default="/v2/strains/create", help="write route path")
    parser.add_argument("--batch-size", type=int, default=1, help="rows per request (default 1)")
    parser.add_argument("--submit", action="store_true", help="after validating, ask to submit")
    parser.add_argument("-y", "--yes", action="store_true", help="with --submit, don't ask")
    args = parser.parse_args()
    if args.yes and not args.submit:
        parser.error("--yes only applies with --submit")
    return args


def main() -> None:
    args = parse_args()
    rows = t3.read_rows(args.input or t3.pick_file(title="Request bodies"))
    if not rows:
        sys.exit("The input file has no rows.")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # Routes with no dry run (Smart Lists, uploads, ...) are refused here: there's nothing
        # to validate first. kind="metrc_write" raises SpecError for them.
        route = client.spec.endpoint(args.endpoint, kind="metrc_write")
        shape = "a list" if route.body_is_array else "one object"
        print(f"{route.label()} takes {shape} per request; bulk() wraps rows to match.")

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            args.endpoint,
            rows,
            license=license,
            submit=(True if args.yes else "ask") if args.submit else False,
            batch_size=args.batch_size,
            log_to=f"output/bulk-writes-results__{license}__{stamp}.csv",
        )

    # One RowResult per input row, in order: index, row, status, message, data, error.
    for row in result:
        print(f"  row {row.index}: {row.status:<10} {row.message or ''}")
    print(result.summary())
    print(f"Counts by status: {result.counts()}")
    if not result.ok:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
