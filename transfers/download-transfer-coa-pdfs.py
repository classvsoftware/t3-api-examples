#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Download every lab result (COA) PDF for the packages on one transfer.

Read-only: nothing is sent to Metrc.

The script walks the transfer's deliveries, then each delivery's packages, then
each package's lab results, and saves every attached COA once, as
<manifest>/<package label>__<document id>.pdf.

Usage:
    uv run transfers/download-transfer-coa-pdfs.py
    uv run transfers/download-transfer-coa-pdfs.py --license LIC-00001 --manifest 0000123456
    uv run transfers/download-transfer-coa-pdfs.py --direction outgoing --inactive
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
COA_PDF = "/v2/packages/labresults/document"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-d", "--direction", choices=["incoming", "outgoing"], default="incoming")
    parser.add_argument("--inactive", action="store_true", help="list inactive transfers instead")
    parser.add_argument("-m", "--manifest", help="manifest number (asks if left out)")
    parser.add_argument("-o", "--output", default="output/coas/", help="folder for the PDFs")
    return parser.parse_args()


def find_transfer(
    transfers: list[dict[str, Any]], manifest: str | None, direction: str
) -> dict[str, Any]:
    if manifest is None:
        other = "shipperFacilityName" if direction == "incoming" else "deliveryFacilities"
        return t3.choose(
            "Transfers",
            transfers,
            ["Manifest", "Shipper" if direction == "incoming" else "Destination", "Packages"],
            lambda t: [
                t["manifestNumber"],
                str(t.get(other) or ""),
                str(t.get("packageCount", "")),
            ],
        )
    # Excel drops leading zeros from manifest numbers, so compare without them.
    match = [t for t in transfers if t["manifestNumber"].lstrip("0") == manifest.lstrip("0")]
    if not match:
        sys.exit(
            f"No transfer with manifest {manifest} in this list. Try --inactive or --direction."
        )
    return match[0]


def delivery_ids(
    client: t3.T3Client, license: str, transfer: dict[str, Any], direction: str
) -> list[int]:
    # An incoming transfer row is one delivery and carries its ID. An outgoing transfer
    # can go to several destinations, each its own delivery.
    if direction == "incoming":
        return [transfer["deliveryId"]]
    deliveries = client.collect(
        "METRC_TRANSFER_DELIVERIES",
        license=license,
        params={"manifestNumber": transfer["manifestNumber"]},
    )
    return [d["id"] for d in deliveries]


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        transfers = client.collect(COLLECTIONS[(args.direction, args.inactive)], license=license)
        if not transfers:
            print(f"No matching {args.direction} transfers for {license}.")
            return
        transfer = find_transfer(transfers, args.manifest, args.direction)
        manifest = transfer["manifestNumber"]

        packages = []
        for delivery_id in delivery_ids(client, license, transfer, args.direction):
            packages += client.collect(
                "METRC_TRANSFER_PACKAGES", license=license, params={"deliveryId": delivery_id}
            )

        # Lab results are per package; several results often share one COA document.
        documents: dict[tuple[int, int], str] = {}
        for package in packages:
            results = client.collect(
                "METRC_PACKAGE_LABRESULTS",
                license=license,
                params={"packageId": package["packageId"]},
            )
            for result in results:
                if doc := result.get("labTestResultDocumentFileId"):
                    documents[(package["packageId"], doc)] = package["packageLabel"]

        print(f"{manifest}: {len(packages)} package(s), {len(documents)} COA document(s).")
        for (package_id, doc), label in documents.items():
            path = client.download(
                COA_PDF,
                Path(args.output) / manifest / f"{label}__{doc}.pdf",
                license=license,
                params={"packageId": package_id, "labTestResultDocumentFileId": doc},
            )
            print(f"Saved {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
