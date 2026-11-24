#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Export outgoing transfers created in a date range, active and inactive, to one CSV file.

Read-only: nothing is sent to Metrc.

The date range is filtered on the server, on createdDateTime. --until is
inclusive. Each row says whether it came from the active or inactive list in
the transferState column.

Usage:
    uv run transfers/export-outgoing-transfers.py
    uv run transfers/export-outgoing-transfers.py --license LIC-00001 \\
        --since 2026-01-01 --until 2026-06-30
"""

import argparse
import sys
from datetime import date, timedelta

import t3api_utils as t3

COLLECTIONS = {
    "active": "METRC_OUTGOING_ACTIVE_TRANSFERS",
    "inactive": "METRC_OUTGOING_INACTIVE_TRANSFERS",
}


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
        default=date.today() - timedelta(days=30),
        help="first day, YYYY-MM-DD (default: 30 days ago)",
    )
    parser.add_argument(
        "--until", type=date.fromisoformat, default=date.today(), help="last day (default: today)"
    )
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    # Dates compare as UTC timestamps; the day after --until makes the range inclusive.
    window = [
        f"createdDateTime__gte:{args.since.isoformat()}T00:00:00.000Z",
        f"createdDateTime__lt:{(args.until + timedelta(days=1)).isoformat()}T00:00:00.000Z",
    ]
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        transfers = []
        for state, endpoint in COLLECTIONS.items():
            rows = client.collect(
                endpoint, license=license, filter=window, sort="createdDateTime:asc"
            )
            transfers += [{**row, "transferState": state} for row in rows]

    if not transfers:
        print(f"No outgoing transfers for {license} from {args.since} to {args.until}.")
        return
    path = t3.to_csv(transfers, args.output)
    print(f"Saved {len(transfers):,} outgoing transfers ({args.since} to {args.until}) to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
