#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils[tui]>=2.1.0"]
# ///
"""Load a collection and browse it row by row in the terminal inspector.

Read-only: nothing is sent to Metrc.

t3.inspect() opens a full-screen viewer for a list of rows, nested fields and
all. It needs the [tui] extra, which this script's header installs. Keys:
Left and Right move between rows, / searches, ? shows help, Q quits.

It needs a terminal. To look at a saved file instead, run `t3api inspect FILE`.

Usage:
    uv run basics/browse-in-the-inspector.py
    uv run basics/browse-in-the-inspector.py --endpoint METRC_ACTIVE_ITEMS --license LIC-00001
"""

import argparse
import sys

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-e", "--endpoint", default="METRC_ACTIVE_PACKAGES", help="collection ID or path"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not sys.stdout.isatty():
        sys.exit("The inspector needs a terminal. Use basics/export-a-collection.py instead.")
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        rows = client.collect(args.endpoint, license=license)

    if not rows:
        print(f"{args.endpoint} returned no rows for {license}.")
        return
    t3.inspect(rows, title=f"{args.endpoint} · {license} · {len(rows):,} rows")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
