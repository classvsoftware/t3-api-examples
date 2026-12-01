#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Create one package from a harvest, answering a few questions in the terminal.

Changes Metrc data: creates one package, pulling weight from one harvest. The
request is checked with a dry run and shown to you, and nothing is sent to
Metrc until you confirm. Try it with --sandbox first.

Every question can also be answered with a flag, so the script can run
unattended: --harvest, --item, --tag, --quantity, --unit and --location.

Usage:
    uv run cultivation/create-packages-from-harvest.py --sandbox
    uv run cultivation/create-packages-from-harvest.py --license LIC-00001 \\
        --harvest "2026-10-22-Room 1-H" --item Flower --tag 1A4FF0300000029000000123 \\
        --quantity 450 --unit g --location Vault --yes
"""

import argparse
import sys
from datetime import date
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/harvests/create/packages"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--harvest", help="harvest name")
    parser.add_argument("--item", help="item name for the new package")
    parser.add_argument("--tag", help="unused package tag label")
    parser.add_argument("--quantity", type=float, help="weight to take from the harvest")
    parser.add_argument("--unit", help="unit abbreviation, such as g (default: the harvest's)")
    parser.add_argument("--location", help="location name for the new package")
    parser.add_argument("--note", default="", help="note on the new package")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def pick(
    rows: list[dict[str, Any]], wanted: str | None, key: str, title: str, columns: list[str]
) -> dict[str, Any]:
    """The row whose `key` matches the flag, or one the person picks from a table."""
    if not rows:
        sys.exit(f"No {title.lower()} available for this license.")
    if wanted is None:
        return t3.choose(title, rows, columns, lambda r: [str(r.get(c) or "") for c in columns])
    match = [r for r in rows if str(r[key]).lower() == wanted.lower()]
    if not match:
        sys.exit(f"{wanted!r} doesn't match any of the {title.lower()} for this license.")
    return match[0]


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # Each list comes from the route itself: what it can package, and with what.
        harvests = client.collect(f"{ENDPOINT}/source-harvests", license=license)
        harvest = pick(
            harvests,
            args.harvest,
            "name",
            "Harvests",
            ["name", "currentWeight", "unitOfWeightAbbreviation"],
        )
        items = client.collect(f"{ENDPOINT}/source-items", license=license)
        item = pick(items, args.item, "name", "Items", ["name", "productCategoryName"])
        # There can be thousands of unused tags, so look up a given one on the server.
        tag_filter = [f"label__eq:{args.tag}"] if args.tag else None
        tags = client.collect(
            f"{ENDPOINT}/source-tags", license=license, filter=tag_filter, mask=["id", "label"]
        )
        tag = pick(tags, args.tag, "label", "Tags", ["label"])
        inputs = client.get(f"{ENDPOINT}/inputs", license=license)
        unit = pick(
            inputs["unitsOfMeasure"],
            args.unit or harvest["unitOfWeightAbbreviation"],
            "abbreviation",
            "Units",
            ["abbreviation", "name"],
        )
        location = pick(inputs["locations"], args.location, "name", "Locations", ["name"])
        quantity = args.quantity
        if quantity is None:
            quantity = t3.ask(f"Weight to package, in {unit['abbreviation']}", parse=float)
        if quantity <= 0:
            sys.exit("The quantity must be above 0.")

        body = {
            "tagId": tag["id"],
            "itemId": item["id"],
            "unitOfMeasureId": unit["id"],
            "locationId": location["id"],
            "actualDate": date.today().isoformat(),
            "note": args.note,
            "ingredients": [{"harvestId": harvest["id"], "quantity": quantity}],
        }
        # Dry run first. A rejected body raises t3.ValidationError with the server's reason.
        client.post(ENDPOINT, license=license, json=[body])
        summary = (
            f"package {tag['label']}: {quantity:g} {unit['abbreviation']} of {item['name']} "
            f"from {harvest['name']}, in {location['name']}"
        )
        print(f"Passed validation: {summary}")
        print("A dry run checks format, not whether Metrc will accept the change.")

        where = "the Metrc sandbox" if client.sandbox else "Metrc"
        if args.yes or t3.confirm(f"Create this package in {where} for {license}?"):
            client.post(ENDPOINT, license=license, json=[body], submit=True)
            print(f"Created {summary}.")
        else:
            print("Nothing was created.")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
