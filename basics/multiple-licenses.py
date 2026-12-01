#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Load active packages for several licenses at once, and count them per license.

Read-only: nothing is sent to Metrc.

Pass collect() a list of licenses and it loads each in turn and joins the
results. Every row carries its own licenseNumber, so you can tell them apart.
With no --license, this loads every license your login can see.

Usage:
    uv run basics/multiple-licenses.py
    uv run basics/multiple-licenses.py --license LIC-00001 --license LIC-00002
"""

import argparse
import sys
from collections import Counter

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_PACKAGES"
MASK = ["licenseNumber", "id", "label", "item.name", "quantity", "unitOfMeasureAbbreviation"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument(
        "-l", "--license", action="append", help="license number; repeat (default: all)"
    )
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        licenses = args.license or [lic["licenseNumber"] for lic in client.licenses()]
        print(f"Loading active packages for {len(licenses)} license(s)...")
        packages = client.collect(ENDPOINT, license=licenses, mask=MASK)

    counts = Counter(p["licenseNumber"] for p in packages)
    for license in licenses:
        print(f"  {license:<16} {counts.get(license, 0):>7,}")
    print(f"  {'total':<16} {len(packages):>7,}")
    if not packages:
        return

    # One file for every license. Its name says "multiple" where a license would go.
    path = t3.to_csv(packages, args.output, name="active-packages")
    print(f"Saved to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
