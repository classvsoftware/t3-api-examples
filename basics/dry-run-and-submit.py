#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Make one write the safe way: dry run, confirm, then submit. Creates one strain.

Changes Metrc data: creates one strain, but only after a dry run passes and you
answer yes. Try it in the sandbox first: add --sandbox.

Every Metrc write route works the same way. Without submit=True the request is
a dry run: T3 checks its format and nothing reaches Metrc. A dry run doesn't
check your data, though, so this script also checks that no active strain
already has the name before asking.

Usage:
    uv run basics/dry-run-and-submit.py --sandbox
    uv run basics/dry-run-and-submit.py --sandbox --name "Example Kush" --thc 22 --cbd 0.5 --yes
"""

import argparse
import sys

import t3api_utils as t3

ENDPOINT = "/v2/strains/create"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-n", "--name", help="strain name (asks if left out)")
    parser.add_argument("--thc", type=float, default=0.0, help="THC level (default 0)")
    parser.add_argument("--cbd", type=float, default=0.0, help="CBD level (default 0)")
    parser.add_argument("--indica", type=float, default=50.0, help="indica %% (default 50)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def build_body(name: str, thc: float, cbd: float, indica: float) -> dict[str, object]:
    """The request body for one strain. Sativa makes up the rest of 100%."""
    return {
        "name": name,
        "thcLevel": thc,
        "cbdLevel": cbd,
        "indicaPercentage": indica,
        "sativaPercentage": 100 - indica,
        "testingStatus": "None",  # or "InHouse", "ThirdParty"
    }


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        name = (args.name or t3.ask("Strain name")).strip()

        # 1. Check the data yourself: a dry run won't notice a duplicate name.
        existing = client.collect("METRC_ACTIVE_STRAINS", license=license, mask=["name"])
        if any(s["name"].strip().lower() == name.lower() for s in existing):
            sys.exit(f"{license} already has an active strain named {name!r}.")

        # 2. Dry run. Most write routes take a list, even for one object.
        body = build_body(name, args.thc, args.cbd, args.indica)
        try:
            check = client.post(ENDPOINT, license=license, json=[body])
        except t3.ValidationError as exc:
            sys.exit(f"The dry run rejected the strain: {exc.detail}")
        if check.dry_run:
            print("The dry run passed: the body is well formed. Nothing is in Metrc yet.")

        # 3. Confirm, then 4. submit.
        where = "the sandbox" if client.sandbox else license
        if not (args.yes or t3.confirm(f"Create the strain {name!r} in {where}?")):
            print("Nothing submitted.")
            return
        result = client.post(ENDPOINT, license=license, json=[body], submit=True)
    print(f"{result.message}: created the strain {name!r}.")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
