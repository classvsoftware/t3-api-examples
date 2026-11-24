#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Search packages, plants, transfers, items and more for a label, name or number.

Read-only: nothing is sent to Metrc.

/v2/search runs one text query against many collections at once and returns a
single ranked list. It works out what kind of text you typed (a tag label, a
name, a number) and only searches the fields that can hold it. Each hit says
which collection it came from and carries the full matching row.

Usage:
    uv run basics/search.py
    uv run basics/search.py --query "Blue Dream" --license LIC-00001 --license LIC-00002
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3

ENDPOINT = "/v2/search"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument(
        "-l", "--license", action="append", help="license number; repeat (asks if left out)"
    )
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-q", "--query", help="text to search for (asks if left out)")
    parser.add_argument("-o", "--output", default="output/", help="JSON file or folder to write")
    return parser.parse_args()


def output_path(output: str, name: str) -> Path:
    """`output` itself, or `name` inside it when it's a folder."""
    if output.endswith(("/", os.sep)) or Path(output).is_dir():
        return Path(output) / name
    return Path(output)


def describe(entry: dict) -> str:
    """A short name for a matched row, whatever kind of object it is."""
    for field in ("label", "manifestNumber", "receiptNumber", "name"):
        if entry.get(field):
            return str(entry[field])
    return str(entry.get("id", ""))


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        licenses = args.license or [client.license or client.pick_license()]
        query = args.query or t3.ask("Search for")
        # licenseNumber is a list on this route, so several licenses go in one request.
        result = client.get(ENDPOINT, license=licenses, params={"query": query})

    hits = result["data"]
    formats = ", ".join(result.get("detectedQueryFormats") or [])
    print(f"{len(hits)} hit(s) for {query!r} (read as {formats}):")
    for hit in hits:
        exact = "exact" if hit.get("isExactMatch") else "partial"
        print(
            f"  {hit['objectType']:<12} {describe(hit['matchedEntry']):<28} "
            f"{hit['licenseNumber']:<12} {hit['t3EndpointId']}  ({exact})"
        )
    if hits:
        # Hits have no dataModel of their own, so name the file here.
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        print(f"Saved to {t3.to_json(hits, output_path(args.output, f'search__{stamp}.json'))}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
