#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Export the Metrc history of packages to CSV, one row per history event.

Read-only: nothing is sent to Metrc.

History is the package's audit trail: who packaged, moved, adjusted or
transferred it, and when. By default this covers every active package. Pass
--label for one package, or --inactive for finished and transferred packages,
which can be a very large list.

Usage:
    uv run packages/export-package-history.py
    uv run packages/export-package-history.py --license LIC-00001 --label 1A4FF0300000029000000123
"""

import argparse
import sys
from typing import Any

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("--label", help="only this package")
    parser.add_argument("--inactive", action="store_true", help="inactive packages instead")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def one_row_per_event(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each history event, with its package's label in front and its lines joined."""
    return [
        {
            "packageLabel": package["label"],
            **event,
            "descriptions": "\n".join(event.get("descriptions") or []),
        }
        for package in packages
        for event in package.get("history") or []
    ]


def main() -> None:
    args = parse_args()
    endpoint = "METRC_INACTIVE_SUPERPACKAGES" if args.inactive else "METRC_ACTIVE_SUPERPACKAGES"
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # include=["history"] attaches each package's history. The server caps super
        # collections at 50 rows per page.
        packages = client.collect(
            endpoint,
            license=license,
            include=["history"],
            filter=[f"label__eq:{args.label}"] if args.label else None,
            page_size=50,
        )

    events = one_row_per_event(packages)
    if not events:
        print(f"No package history found for {license}.")
        return
    path = t3.to_csv(events, args.output, name="package-history")
    print(f"Saved {len(events):,} history events for {len(packages):,} packages to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
