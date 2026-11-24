#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Download transfer manifest PDFs: one transfer you pick, the ones you name, or all of them.

Read-only: nothing is sent to Metrc.

Each PDF is saved as <manifest number>.pdf. By default the script lists active
incoming transfers; --direction outgoing and --inactive pick the other lists.

Usage:
    uv run transfers/download-manifest-pdfs.py
    uv run transfers/download-manifest-pdfs.py --license LIC-00001 --manifest 0000123456
    uv run transfers/download-manifest-pdfs.py --license LIC-00001 --direction outgoing \\
        --inactive --all
"""

import argparse
import sys
from pathlib import Path
from typing import Any

import t3api_utils as t3

COLLECTIONS = {
    ("incoming", False): "METRC_INCOMING_ACTIVE_TRANSFERS",
    ("incoming", True): "METRC_INCOMING_INACTIVE_TRANSFERS",
    ("outgoing", False): "METRC_OUTGOING_ACTIVE_TRANSFERS",
    ("outgoing", True): "METRC_OUTGOING_INACTIVE_TRANSFERS",
}
MANIFEST_PDF = "/v2/transfers/manifest"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-d", "--direction", choices=["incoming", "outgoing"], default="incoming")
    parser.add_argument("--inactive", action="store_true", help="list inactive transfers instead")
    parser.add_argument("-m", "--manifest", action="append", help="manifest number (repeatable)")
    parser.add_argument("--all", action="store_true", help="download every transfer in the list")
    parser.add_argument("-o", "--output", default="output/manifests/", help="folder for the PDFs")
    return parser.parse_args()


def choose_transfers(transfers: list[dict[str, Any]], args: argparse.Namespace) -> list[str]:
    """The manifest numbers to download, from --all, --manifest, or a picker."""
    if args.all:
        return [t["manifestNumber"] for t in transfers]
    if args.manifest:
        return args.manifest
    other = "shipperFacilityName" if args.direction == "incoming" else "deliveryFacilities"
    chosen = t3.choose(
        "Transfers",
        transfers,
        ["Manifest", "Shipper" if args.direction == "incoming" else "Destination", "Packages"],
        lambda t: [t["manifestNumber"], str(t.get(other) or ""), str(t.get("packageCount", ""))],
    )
    return [chosen["manifestNumber"]]


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        transfers = []
        if not args.manifest:
            transfers = client.collect(
                COLLECTIONS[(args.direction, args.inactive)], license=license
            )
            if not transfers:
                state = "inactive" if args.inactive else "active"
                print(f"No {state} {args.direction} transfers for {license}.")
                return

        manifests = choose_transfers(transfers, args)
        for number in manifests:
            path = client.download(
                MANIFEST_PDF,
                Path(args.output) / f"{number}.pdf",
                license=license,
                params={"manifestNumber": number},
            )
            print(f"Saved {path}")
    print(f"Downloaded {len(manifests):,} manifest(s).")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
