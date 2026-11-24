#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Finish the harvests listed in a CSV file.

Changes Metrc data: each row finishes one active harvest, which moves it to
Metrc's inactive list (it can be unfinished later). Every row is checked
against your current harvests first, and nothing is sent to Metrc until you
confirm. Try it with --sandbox first.

Input CSV, one row per harvest. actualDate may be left blank for today:

    name,actualDate
    2026-10-22-Flower Room 1-H,2026-11-20

Finished harvests leave the active list, so a re-run stops on rows that already
went through. If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run cultivation/finish-harvests-from-csv.py --sandbox
    uv run cultivation/finish-harvests-from-csv.py --input harvests.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/harvests/finish"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of harvests (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def build_rows(entries: list[dict[str, Any]], harvest_ids: dict[str, int]) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops on an unknown harvest or a bad date."""
    rows, problems = [], []
    for line, entry in enumerate(entries, start=2):  # line 1 is the header
        name = entry["name"].strip()
        when = (entry.get("actualDate") or "").strip() or date.today().isoformat()
        try:
            date.fromisoformat(when)
        except ValueError:
            problems.append(f"line {line}: actualDate {when!r} isn't YYYY-MM-DD")
            continue
        if name not in harvest_ids:
            problems.append(f"line {line}: no active harvest named {name!r}")
            continue
        rows.append({"id": harvest_ids[name], "actualDate": when})
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of harvests to finish")
    entries = t3.read_rows(path)
    if not entries or "name" not in entries[0]:
        sys.exit(f"{path} needs a name column.")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        harvests = client.collect("METRC_ACTIVE_HARVESTS", license=license, mask=["id", "name"])
        rows = build_rows(entries, {h["name"]: h["id"] for h in harvests})

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/finish-harvests-results__{license}__{stamp}.csv",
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
