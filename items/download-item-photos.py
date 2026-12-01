#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Download the product, label and packaging photos attached to your items.

Read-only: nothing is sent to Metrc.

Photos are saved as <output>/<item name>/<file name>. Pass --item to download
one item's photos only.

Usage:
    uv run items/download-item-photos.py
    uv run items/download-item-photos.py --license LIC-00001 --item "Blue Dream Flower"
"""

import argparse
import re
import sys
from pathlib import Path

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_SUPERITEMS"
PHOTO_FILE = "/v2/items/images/file"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--item", help="only this item (exact name)")
    parser.add_argument("-o", "--output", default="output/item-photos/", help="folder to save into")
    return parser.parse_args()


def folder_name(name: str) -> str:
    """An item name that's safe to use as a folder name."""
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "unnamed"


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The super collection's "images" include lists each item's photo files.
        # The server caps this collection at 50 rows per page.
        items = client.collect(
            ENDPOINT,
            license=license,
            include=["images"],
            filter=[f"name__eq:{args.item}"] if args.item else None,
            page_size=50,
        )
        photos = [(item, image) for item in items for image in item.get("images") or []]
        if not photos:
            print(f"No item photos found for {license} ({len(items):,} item(s) checked).")
            return

        for item, image in photos:
            target = Path(args.output) / folder_name(item["name"]) / Path(image["fileName"]).name
            client.download(
                PHOTO_FILE,
                target,
                license=license,
                params={
                    "itemId": item["id"],
                    "imageFileId": image["imageFileId"],
                    "fileType": image["fileType"],
                },
            )
            print(f"Saved {target}")

    print(f"Downloaded {len(photos):,} photo(s) for {len(items):,} item(s).")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
