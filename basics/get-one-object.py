#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Fetch one package by its ID and save it as JSON.

Read-only: nothing is sent to Metrc.

Many collection IDs also name a single-object route: METRC_ACTIVE_PACKAGES is
both /v2/packages/active and /v2/packages/active/{object_id}. Pass object_id=
to get() to pick the single object. A missing ID raises t3.NotFound.

For many objects, don't loop over get(): load the collection with a filter, or
a super collection with include=, instead.

Usage:
    uv run basics/get-one-object.py
    uv run basics/get-one-object.py --license LIC-00001 --id 3583801
"""

import argparse
import sys

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_PACKAGES"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--id", type=int, help="package ID, not label (asks if left out)")
    parser.add_argument("-o", "--output", default="output/", help="JSON file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        package_id = args.id or t3.ask("Package ID", parse=int)
        try:
            package = client.get(ENDPOINT, object_id=package_id, license=license)
        except t3.NotFound:
            sys.exit(f"No active package with ID {package_id} on {license}.")

    item = package.get("item") or {}
    print(f"{package['label']}: {package['quantity']} {package['unitOfMeasureAbbreviation']}")
    print(f"  Item:     {item.get('name')}")
    print(f"  Location: {package.get('locationName')}")
    print(f"  Packaged: {package.get('packagedDate')}")
    print(f"Saved to {t3.to_json(package, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
