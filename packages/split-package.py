#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Split part of one package into a new package with its own tag.

Changes Metrc data: creates one new package from a source package. The request
is checked with a dry run first, and nothing is sent to Metrc until you confirm.

It asks for the source package, the new tag, the quantity and the location,
unless you pass them as flags. The new package keeps the source package's item
and unit of measure, and is dated today unless you pass --date.

Usage:
    uv run packages/split-package.py
    uv run packages/split-package.py --license LIC-00001 --source 1A4FF0300000029000000123 \\
        --tag 1A4FF0300000029000000999 --quantity 5 --location Vault --yes
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from datetime import date
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/packages/create"
SOURCES = "METRC_CREATE_PACKAGES_SOURCE_PACKAGES"
TAGS = "METRC_CREATE_PACKAGES_SOURCE_TAGS"
SOURCE_FIELDS = "id,label,item.id,item.name,quantity,unitOfMeasureId,unitOfMeasureAbbreviation"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--source", help="label of the package to take from")
    parser.add_argument("--tag", help="unused tag label for the new package")
    parser.add_argument("--quantity", type=float, help="quantity to move into the new package")
    parser.add_argument("--location", help="location name for the new package")
    parser.add_argument(
        "--date", type=date.fromisoformat, default=date.today(), help="date (YYYY-MM-DD)"
    )
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def unit_of(package: dict[str, Any]) -> str:
    return str(package["unitOfMeasureAbbreviation"])


def pick(
    rows: Sequence[dict[str, Any]],
    wanted: str | None,
    key: str,
    title: str,
    columns: list[str],
    render: Callable[[dict[str, Any]], list[str]],
) -> dict[str, Any]:
    """The row whose `key` equals `wanted`, or the one the person picks from a table."""
    if not rows:
        sys.exit(
            f"No {title.lower()} {wanted!r} available."
            if wanted
            else f"No {title.lower()} available."
        )
    if wanted is None:
        return t3.choose(title, rows, columns, render)
    found = next((row for row in rows if row.get(key) == wanted), None)
    if found is None:
        sys.exit(f"No {title.lower()} {wanted!r}.")
    return found


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The create route lists the packages it can take from, the unused tags it accepts,
        # and (in its inputs) the locations a new package can go to.
        packages = client.collect(SOURCES, license=license, mask=SOURCE_FIELDS)
        source = pick(
            [p for p in packages if p["quantity"] > 0],
            args.source,
            "label",
            "Source package",
            ["Label", "Item", "Quantity"],
            lambda p: [p["label"], p["item"]["name"], f"{p['quantity']:g} {unit_of(p)}"],
        )
        # There can be thousands of unused tags, so look up a given one on the server.
        tag_filter = [f"label__eq:{args.tag}"] if args.tag else None
        tags = client.collect(TAGS, license=license, filter=tag_filter, mask=["id", "label"])
        tag = pick(tags, args.tag, "label", "Tag", ["Tag"], lambda t: [t["label"]])
        locations = client.get(f"{ENDPOINT}/inputs", license=license)["locations"]
        location = pick(
            locations, args.location, "name", "Location", ["Location"], lambda r: [r["name"]]
        )

        def within_source(text: str) -> float:
            value = float(text)
            if not 0 < value <= source["quantity"]:
                raise ValueError(f"Enter a number above 0 and up to {source['quantity']:g}.")
            return value

        if args.quantity is None:
            quantity = t3.ask(f"Quantity to take, in {unit_of(source)}", parse=within_source)
        else:
            try:
                quantity = within_source(str(args.quantity))
            except ValueError as exc:
                sys.exit(f"--quantity: {exc}")

        unit_id = source["unitOfMeasureId"]
        body = {
            "actualDate": args.date.isoformat(),
            "ingredients": [
                {"packageId": source["id"], "quantity": quantity, "unitOfMeasureId": unit_id}
            ],
            # Keep the source's item. Retail licenses don't own items, so they must do this.
            "itemId": source["item"]["id"],
            "useSameItem": True,
            "locationId": location["id"],
            "quantity": quantity,
            "tagId": tag["id"],
            "unitOfMeasureId": unit_id,
        }

        # Dry run first. A rejected body raises t3.ValidationError with the server's reason.
        client.post(ENDPOINT, license=license, json=[body])
        print(
            f"New package {tag['label']}: {quantity:g} {unit_of(source)} of "
            f"{source['item']['name']} from {source['label']}, in {location['name']}, "
            f"dated {args.date.isoformat()}."
        )
        where = "the Metrc sandbox" if client.sandbox else "Metrc"
        if args.yes or t3.confirm(f"Create it in {where} for {license}?"):
            client.post(ENDPOINT, license=license, json=[body], submit=True)
            print(f"Created package {tag['label']}.")
        else:
            print("Nothing was sent to Metrc.")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
