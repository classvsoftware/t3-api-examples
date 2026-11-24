#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Load only the rows and fields you need, sorted, by asking the server to filter.

Read-only: nothing is sent to Metrc.

Three collect() arguments make the server do the work, so fewer pages load:

  filter  "field__op:value", one string or a list. Strings take contains,
          doesnotcontain, eq, neq, startswith and endswith; numbers and dates
          take lt, lte, eq, neq, gt and gte. Several filters must all match
          (pass filter_logic="or" to match any). Dates are ISO 8601.
  sort    "field:asc" or "field:desc", one top-level field.
  mask    the fields to return. Dotted paths such as item.name work. Keep
          dataModel and licenseNumber in it so to_csv() can name the file.

By default this loads active packages packaged in the last 30 days that aren't
on hold, newest first, with a handful of fields.

Usage:
    uv run basics/filter-sort-mask.py
    uv run basics/filter-sort-mask.py --license LIC-00001 --filter "item.name__contains:gummy"
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_PACKAGES"
SORT = "packagedDate:desc"
MASK = [
    "dataModel", "licenseNumber", "id", "label", "item.name",
    "quantity", "unitOfMeasureAbbreviation", "packagedDate",
]  # fmt: skip


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-f",
        "--filter",
        action="append",
        help="field__op:value; repeat for more (replaces the default)",
    )
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def default_filters() -> list[str]:
    """Packaged in the last 30 days, and not on hold."""
    since = (datetime.now(UTC) - timedelta(days=30)).strftime("%Y-%m-%dT00:00:00.000Z")
    return [f"packagedDate__gte:{since}", "isOnHold__eq:false"]


def main() -> None:
    args = parse_args()
    filters = args.filter or default_filters()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        packages = client.collect(ENDPOINT, license=license, filter=filters, sort=SORT, mask=MASK)

    print(f"Filters: {', '.join(filters)}")
    if not packages:
        print(f"No active packages for {license} match.")
        return
    print(f"{len(packages):,} packages match. The newest:")
    for p in packages[:5]:
        item = (p.get("item") or {}).get("name")
        quantity = f"{p['quantity']} {p['unitOfMeasureAbbreviation']}"
        print(f"  {p['packagedDate']}  {p['label']}  {quantity:<10} {item}")
    print(f"Saved to {t3.to_csv(packages, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
