#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Void outgoing transfers listed by manifest number in a CSV file.

Changes Metrc data: each row voids one active outgoing transfer. Every row is
checked against your current transfers first, and nothing is sent to Metrc
until you confirm. A voided transfer can't be restored.

Input CSV, one row per transfer:

    manifestNumber
    0000123456

Voided transfers leave the active list, so a re-run stops on rows that already
went through. If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run transfers/void-transfers-from-csv.py
    uv run transfers/void-transfers-from-csv.py --input voids.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/transfers/void"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-i", "--input", type=Path, help="CSV of manifest numbers (asks if left out)"
    )
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_manifests(path: Path) -> list[str]:
    """Read the CSV and stop if it has no manifestNumber column."""
    rows = t3.read_rows(path)
    if not rows or "manifestNumber" not in rows[0]:
        sys.exit(f"{path} needs a manifestNumber column.")
    return [row["manifestNumber"].strip() for row in rows]


def build_rows(manifests: list[str], transfer_ids: dict[str, int]) -> list[dict[str, Any]]:
    """One body per manifest. Stops if any manifest isn't an active outgoing transfer."""
    problems, seen = [], set()
    for line, number in enumerate(manifests, start=2):  # line 1 is the header
        key = number.lstrip("0")
        if key not in transfer_ids:
            problems.append(f"line {line}: no active outgoing transfer {number}")
        elif key in seen:
            problems.append(f"line {line}: {number} is listed twice")
        seen.add(key)
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return [{"id": transfer_ids[number.lstrip("0")]} for number in manifests]


def main() -> None:
    args = parse_args()
    manifests = read_manifests(args.input or t3.pick_file(title="CSV of manifest numbers"))

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # Only active outgoing transfers can be voided. Excel drops the leading
        # zeros of manifest numbers, so match without them.
        transfers = client.collect(
            "METRC_OUTGOING_ACTIVE_TRANSFERS", license=license, mask=["id", "manifestNumber"]
        )
        rows = build_rows(manifests, {t["manifestNumber"].lstrip("0"): t["id"] for t in transfers})

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/void-transfers-results__{license}__{stamp}.csv",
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
