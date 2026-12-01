#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Create one item: a product type, such as "Blue Dream Flower", that packages are made of.

Changes Metrc data: creates one item. The request is checked with a dry run
first, and nothing is sent to Metrc until you confirm.

It asks for the name, product category, strain (when the category needs one),
unit of measure, and administration method (when the category needs one),
unless you pass them as flags. Some categories need more, such as THC content
per unit or photos. For those, the script lists what's missing and stops.

Usage:
    uv run items/create-item.py
    uv run items/create-item.py --license LIC-00001 --name "Blue Dream Flower" \\
        --category Buds/Flower --strain "Blue Dream" --unit Grams --yes
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/items/create"
# Category requirements this script fills in. Any other requires* flag stops it.
HANDLED = {"requiresStrain", "requiresAdministrationMethod", "requiresApproval"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--name", help="item name")
    parser.add_argument("--category", help="product category name, such as Buds/Flower")
    parser.add_argument("--strain", help="strain name, for categories that need one")
    parser.add_argument("--unit", help="unit of measure name, such as Grams or Each")
    parser.add_argument("--administration-method", help="for categories that need one")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def by_name(row: dict[str, Any]) -> list[str]:
    return [row["name"]]


def pick(
    rows: Sequence[dict[str, Any]],
    wanted: str | None,
    title: str,
    render: Callable[[dict[str, Any]], list[str]],
) -> dict[str, Any]:
    """The row named `wanted`, or the one the person picks from a table."""
    if not rows:
        sys.exit(f"No {title.lower()} available for this license.")
    if wanted is None:
        return t3.choose(title, rows, [title], render)
    found = next((row for row in rows if row["name"] == wanted), None)
    if found is None:
        sys.exit(f"No {title.lower()} {wanted!r}. Choices: {', '.join(r['name'] for r in rows)}")
    return found


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        inputs = client.get(f"{ENDPOINT}/inputs", license=license)
        existing = {
            i["name"] for i in client.collect("METRC_ACTIVE_ITEMS", license=license, mask=["name"])
        }

        name = args.name or t3.ask("Item name")
        if name in existing:
            sys.exit(f"{license} already has an active item named {name!r}.")

        category = pick(inputs.get("itemCategories") or [], args.category, "Category", by_name)
        unfilled = [
            k for k, v in category.items() if k.startswith("requires") and v and k not in HANDLED
        ]
        if unfilled:
            sys.exit(
                f"{category['name']} also needs {', '.join(unfilled)}, which this script doesn't "
                "fill in. Choose another category, or add those fields to the body below."
            )

        # Units must match how the category is measured: by weight, volume or count.
        units = [
            u
            for u in inputs.get("unitsOfMeasure") or []
            if u["quantityType"] == category["quantityType"]
        ]
        unit = pick(units, args.unit, "Unit", lambda u: [f"{u['name']} ({u['abbreviation']})"])

        body: dict[str, Any] = {
            "name": name,
            "productCategoryId": category["id"],
            "unitOfMeasureId": unit["id"],
        }
        if category["requiresStrain"]:
            strain = pick(inputs.get("strains") or [], args.strain, "Strain", by_name)
            body["strainId"] = strain["id"]
        if category["requiresAdministrationMethod"]:
            body["administrationMethod"] = args.administration_method or t3.ask(
                "Administration method"
            )

        # Dry run first. A rejected body raises t3.ValidationError with the server's reason.
        client.post(ENDPOINT, license=license, json=[body])
        print(f"Item {name!r}: {category['name']}, measured in {unit['name']}.")
        where = "the Metrc sandbox" if client.sandbox else "Metrc"
        if args.yes or t3.confirm(f"Create it in {where} for {license}?"):
            client.post(ENDPOINT, license=license, json=[body], submit=True)
            print(f"Created {name!r}.")
        else:
            print("Nothing was sent to Metrc.")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
