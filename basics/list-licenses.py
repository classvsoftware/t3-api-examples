#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""List every license your login can see, and save the list to CSV.

Read-only: nothing is sent to Metrc.

Most T3 calls need a license number. client.licenses() returns the licenses
behind your credential; in the sandbox it returns the sandbox's own licenses,
such as SF-SBX-1-101.

Usage:
    uv run basics/list-licenses.py
    uv run basics/list-licenses.py --sandbox --output sandbox-licenses.csv
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def output_path(output: str, name: str) -> Path:
    """`output` itself, or `name` inside it when it's a folder."""
    if output.endswith(("/", os.sep)) or Path(output).is_dir():
        return Path(output) / name
    return Path(output)


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        licenses = client.licenses()
        hostname = client.hostname

    print(f"{len(licenses)} license(s) on {hostname}:")
    for lic in licenses:
        print(f"  {lic['licenseNumber']:<16} {lic.get('licenseName') or ''}")

    # License rows have no dataModel, so name the file here rather than letting
    # to_csv() name it after the first row's license.
    stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    path = t3.to_csv(licenses, output_path(args.output, f"licenses__{stamp}.csv"))
    print(f"Saved to {path}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
