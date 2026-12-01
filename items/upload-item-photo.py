#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Upload a photo for an item, and print the uploaded file's ID.

Changes Metrc data: uploads one image file. Uploads take effect immediately and
have no dry run, so the script asks before uploading unless you pass --yes.

The upload stores the photo but doesn't attach it to an item. To attach it, put
the printed imageFileId in productPhotos, labelPhotos or packagingPhotos when
you create or update the item.

Usage:
    uv run items/upload-item-photo.py
    uv run items/upload-item-photo.py --input blue-dream.png --type ItemProductImage \\
        --license LIC-00001 --yes
"""

import argparse
import mimetypes
import sys
from pathlib import Path

import t3api_utils as t3

ENDPOINT = "/v2/items/images/file"
# The spec's fileType values for this route.
FILE_TYPES = ["ItemProductImage", "ItemLabelImage", "ItemPackagingImage"]
IMAGE_PATTERNS = ("*.png", "*.jpg", "*.jpeg")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="image file (asks if left out)")
    parser.add_argument("--type", choices=FILE_TYPES, default="ItemProductImage", help="photo kind")
    parser.add_argument("-y", "--yes", action="store_true", help="upload without asking")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(patterns=IMAGE_PATTERNS, title="Photo to upload")
    if not path.is_file():
        sys.exit(f"{path} isn't a file.")
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if not content_type.startswith("image/"):
        sys.exit(f"{path.name} doesn't look like an image ({content_type}).")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        question = (
            f"Upload {path.name} ({path.stat().st_size:,} bytes) as {args.type} for {license}?"
        )
        if not (args.yes or t3.confirm(question)):
            print("Nothing was uploaded.")
            return

        # Multipart upload: the file goes in files=, in httpx's (name, bytes, type) form.
        result = client.post(
            ENDPOINT,
            license=license,
            params={"fileType": args.type},
            files={"file": (path.name, path.read_bytes(), content_type)},
        )

    file_id = result.data.get("imageFileId") if isinstance(result.data, dict) else None
    print(f"Uploaded {path.name}. imageFileId: {file_id}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
