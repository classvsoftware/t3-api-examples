#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Connect to the Metrc sandbox, look around, and optionally move some sandbox plants.

Changes Metrc data: only in the sandbox, and only with --move-to. The script
refuses to write unless it's connected to the sandbox.

The sandbox is a separate copy of Metrc with test data. T3 swaps your normal
credential for a sandbox one, so connect(sandbox=True) is all it takes (or set
T3_SANDBOX=1 to point any script there). Sandbox licenses have their own
numbers, such as SF-SBX-1-101, and usually hold plants, plant batches,
harvests and tags but no packages. Your Metrc account needs sandbox access.

Usage:
    uv run basics/use-the-sandbox.py
    uv run basics/use-the-sandbox.py --license SF-SBX-1-101 --move-to "SBX Indoor Grow Location 1"
"""

import argparse
import sys
from datetime import date, datetime

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="sandbox license number (asks if left out)")
    parser.add_argument("--move-to", help="move vegetative plants to this location (sandbox only)")
    parser.add_argument("--count", type=int, default=1, help="how many plants to move (default 1)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=True) as client:
        # client.sandbox and client.hostname say where you are.
        print(f"Sandbox: {client.sandbox}. Metrc hostname: {client.hostname}")
        for lic in client.licenses():
            print(f"  {lic['licenseNumber']:<16} {lic.get('licenseName') or ''}")

        # In the sandbox, T3_LICENSE and the profile's default license are ignored:
        # they're production licenses, and the sandbox would quietly return nothing.
        license = args.license or client.license or client.pick_license()
        plants = client.collect(
            "METRC_VEGETATIVE_PLANTS", license=license, mask=["id", "label", "locationName"]
        )
        print(f"\n{license} has {len(plants):,} vegetative plant(s).")
        for plant in plants[:5]:
            print(f"  {plant['label']}  in {plant['locationName']}")

        if not args.move_to:
            return
        if not client.sandbox:  # belt and braces: this demo never writes to production
            sys.exit("Refusing to move plants: not connected to the sandbox.")
        if not plants:
            sys.exit("No vegetative plants to move.")

        locations = client.get("/v2/plants/change-locations/inputs", license=license)["locations"]
        location_ids = {loc["name"]: loc["id"] for loc in locations}
        if args.move_to not in location_ids:
            sys.exit(f"No location {args.move_to!r}. Choose from: {', '.join(location_ids)}")

        movable = [p for p in plants if p["locationName"] != args.move_to][: args.count]
        if not movable:
            sys.exit(f"Every vegetative plant is already in {args.move_to!r}.")
        today = date.today().isoformat()
        rows = [
            {"id": p["id"], "locationId": location_ids[args.move_to], "actualDate": today}
            for p in movable
        ]
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            "/v2/plants/change-locations",
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/sandbox-move-plants-results__{license}__{stamp}.csv",
        )
    print(result.summary())
    if not result.ok:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
