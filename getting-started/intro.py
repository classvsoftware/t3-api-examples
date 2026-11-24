#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Start here: log in to T3, list your licenses, and export one license's active packages.

Read-only: nothing is sent to Metrc.

The first time you run this, it asks for your Metrc login and offers to create
a T3 secret key, which it keeps in your operating system's keyring. After that
it runs without asking for anything but a license.

Usage:
    uv run getting-started/intro.py
    uv run getting-started/intro.py --license LIC-00001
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
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # 1. Connect. With no saved login, connect() runs the login flow in the terminal.
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        me = client.whoami()
        print(f"Connected to {client.hostname} as {me.get('username')}.")

        # 2. List every license this login can see.
        licenses = client.licenses()
        print(f"\nYou can see {len(licenses)} license(s):")
        for lic in licenses:
            print(f"  {lic['licenseNumber']:<16} {lic.get('licenseName') or ''}")

        # 3. Pick one and load all of its active packages. collect() fetches every page.
        license = args.license or client.license or client.pick_license()
        packages = client.collect("METRC_ACTIVE_PACKAGES", license=license)

    # 4. Save them. Nested fields such as item.name become their own columns.
    if packages:
        path = t3.to_csv(packages, args.output)
        print(f"\nSaved {len(packages):,} active packages for {license} to {path}")
    else:
        print(f"\n{license} has no active packages.")
    print("\nNext: the scripts in basics/ show one library feature each. See README.md.")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
