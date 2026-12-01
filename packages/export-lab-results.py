#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Export the lab results of every active package to CSV, one row per test result.

Read-only: nothing is sent to Metrc.

Each row is one lab test result, with the package's label, item and quantity in
front. Packages without lab results are left out.

Usage:
    uv run packages/export-lab-results.py
    uv run packages/export-lab-results.py --license LIC-00001 --output lab-results.csv
"""

import argparse
import sys
from typing import Any

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_SUPERPACKAGES"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def one_row_per_result(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each lab result, with its package's label, item and quantity in front."""
    return [
        {
            "packageLabel": package["label"],
            "itemName": package["item"]["name"],
            "packageQuantity": package["quantity"],
            "packageUnit": package["unitOfMeasureAbbreviation"],
            **result,
        }
        for package in packages
        for result in package.get("labResults") or []
    ]


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # A super collection attaches related records to each row; include= picks which.
        # The server caps super collections at 50 rows per page.
        packages = client.collect(ENDPOINT, license=license, include=["labResults"], page_size=50)

    results = one_row_per_result(packages)
    if not results:
        print(f"None of the {len(packages):,} active packages for {license} has lab results.")
        return
    path = t3.to_csv(results, args.output, name="lab-results")
    print(f"Saved {len(results):,} lab results for {len(packages):,} packages to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
