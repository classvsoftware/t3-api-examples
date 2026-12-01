#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Void sales receipts listed in a CSV file, unfinalizing any finalized ones first.

Changes Metrc data: finalized receipts are unfinalized, then every listed
receipt is voided. Each step checks every row and asks before submitting, and
nothing is voided unless every finalized receipt was unfinalized first. It's
safe to re-run: receipts already unfinalized go straight to the void step.

Input CSV, one row per receipt:

    receiptNumber
    0012345678

Usage:
    uv run sales/void-sales-receipts-from-csv.py
    uv run sales/void-sales-receipts-from-csv.py --input receipts.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

UNFINALIZE = "/v2/sales/unfinalize"
VOID = "/v2/sales/void"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-i", "--input", type=Path, help="CSV of receipt numbers (asks if left out)"
    )
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_receipts(path: Path) -> list[tuple[int | None, str]]:
    """(line, receipt number) pairs, without leading zeros (Excel often drops them)."""
    rows = t3.read_rows(path)
    if not rows or "receiptNumber" not in rows[0]:
        sys.exit(f"{path} needs a receiptNumber column.")
    listed = [(row.line, (row["receiptNumber"] or "").strip().lstrip("0")) for row in rows]
    blank = [str(line) for line, number in listed if not number]
    if blank:
        sys.exit(f"{path} has a blank receiptNumber on line(s) {', '.join(blank)}.")
    return listed


def find_receipts(
    client: t3.T3Client, license: str, numbers: list[str]
) -> dict[str, dict[str, Any]]:
    """Look up only the listed receipts, filtering on the server."""
    found: dict[str, dict[str, Any]] = {}
    # Unfinalized receipts are in the active list, finalized ones in the inactive list.
    for endpoint in ("METRC_ACTIVE_SALES", "METRC_INACTIVE_SALES"):
        for start in range(0, len(numbers), 50):
            filters = [f"receiptNumber__endswith:{n}" for n in numbers[start : start + 50]]
            rows = client.collect(
                endpoint,
                license=license,
                filter=filters,
                filter_logic="or",
                mask=["id", "receiptNumber", "isFinal"],
            )
            found.update({r["receiptNumber"].lstrip("0"): r for r in rows})
    return found


def main() -> None:
    args = parse_args()
    listed = read_receipts(args.input or t3.pick_file(title="CSV of receipt numbers"))
    numbers = [number for _, number in listed]
    submit = True if args.yes else "ask"
    stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        receipts = find_receipts(client, license, numbers)
        problems = [
            f"line {line}: no sales receipt {number}"
            for line, number in listed
            if number not in receipts
        ]
        if problems:
            sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))

        # 1. Metrc only voids receipts that aren't finalized, so unfinalize those first.
        finalized = [{"id": receipts[n]["id"]} for n in numbers if receipts[n]["isFinal"]]
        if finalized:
            print(
                f"{len(finalized)} of {len(numbers)} receipt(s) are finalized: unfinalizing first."
            )
            step = client.bulk(
                UNFINALIZE,
                finalized,
                license=license,
                submit=submit,
                log_to=f"output/unfinalize-receipts-results__{license}__{stamp}.csv",
            )
            print(step.summary())
            if not step.ok:
                sys.exit(1)
            if not step.submitted:
                print("Nothing was unfinalized, so nothing was voided.")
                return

        # 2. Void every listed receipt.
        result = client.bulk(
            VOID,
            [{"id": receipts[n]["id"]} for n in numbers],
            license=license,
            submit=submit,
            log_to=f"output/void-receipts-results__{license}__{stamp}.csv",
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
