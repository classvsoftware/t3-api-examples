#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Export a collection too big to hold in memory, writing each row as it arrives.

Read-only: nothing is sent to Metrc.

collect() loads every page in parallel and returns one list, which is fastest
but holds every row in memory. iter_rows() takes the same arguments and yields
rows one page at a time, so memory stays flat however many rows there are.
Inactive packages are a good example: they grow forever.

Rows are flattened (item.name becomes its own column) and only the COLUMNS
below are written, so the file stays readable.

Usage:
    uv run basics/stream-a-large-collection.py
    uv run basics/stream-a-large-collection.py --license LIC-00001 --output inactive.csv
"""

import argparse
import csv
import os
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3
from t3api_utils.local import flatten

ENDPOINT = "METRC_INACTIVE_PACKAGES"
COLUMNS = [
    "id", "label", "item.name", "item.productCategoryName", "quantity",
    "unitOfMeasureAbbreviation", "packagedDate", "finishedDate", "archivedDate",
]  # fmt: skip


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def output_path(output: str, name: str) -> Path:
    """`output` itself, or `name` inside it when it's a folder."""
    if output.endswith(("/", os.sep)) or Path(output).is_dir():
        return Path(output) / name
    return Path(output)


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        path = output_path(args.output, f"inactive-packages__{license}__{stamp}.csv")
        path.parent.mkdir(parents=True, exist_ok=True)

        count = 0
        # utf-8-sig adds the byte-order mark Excel needs, as t3.to_csv() does.
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
            writer.writeheader()
            for row in client.iter_rows(ENDPOINT, license=license):
                writer.writerow(flatten(row))
                count += 1
                if count % 1000 == 0:
                    print(f"  {count:,} rows written...")

    print(f"Saved {count:,} inactive packages for {license} to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
