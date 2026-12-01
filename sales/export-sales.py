#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Export sales receipts in a date range, both open and finalized, to one CSV file.

Read-only: nothing is sent to Metrc.

The range is filtered on the server, on salesDateTime, and --until is
inclusive. Open receipts come from Metrc's active list and finalized ones from
the inactive list; the isFinal column tells them apart. --transactions also
loads each receipt's line items, written as JSON in the transactions column.

Usage:
    uv run sales/export-sales.py
    uv run sales/export-sales.py --license LIC-00001 --since 2026-11-01 --until 2026-11-15 \\
        --transactions
"""

import argparse
import sys
from datetime import date, timedelta

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=7),
        help="first day, YYYY-MM-DD (default: 7 days ago)",
    )
    parser.add_argument(
        "--until", type=date.fromisoformat, default=date.today(), help="last day (default: today)"
    )
    parser.add_argument("--transactions", action="store_true", help="include each receipt's items")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    window = [
        f"salesDateTime__gte:{args.since.isoformat()}T00:00:00.000Z",
        f"salesDateTime__lt:{(args.until + timedelta(days=1)).isoformat()}T00:00:00.000Z",
    ]
    # The super collections can attach each receipt's transactions in the same request.
    # They allow at most 50 rows per page; the library's default is 100.
    if args.transactions:
        endpoints = ["METRC_ACTIVE_SUPERSALES", "METRC_INACTIVE_SUPERSALES"]
        extra = {"include": ["transactions"], "page_size": 50}
    else:
        endpoints, extra = ["METRC_ACTIVE_SALES", "METRC_INACTIVE_SALES"], {}

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        sales = []
        for endpoint in endpoints:
            sales += client.collect(
                endpoint, license=license, filter=window, sort="salesDateTime:asc", **extra
            )

    if not sales:
        print(f"No sales receipts for {license} from {args.since} to {args.until}.")
        return
    total = sum(s.get("totalPrice") or 0 for s in sales)
    path = t3.to_csv(sales, args.output)
    span = f"{args.since} to {args.until}"
    print(f"Saved {len(sales):,} receipts (total ${total:,.2f}) from {span} to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
