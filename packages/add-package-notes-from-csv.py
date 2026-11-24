#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Add a note to each package listed in a CSV file.

Changes Metrc data: each row adds one note to one active package. Every row is
checked against your current data first, and nothing is sent to Metrc until you
confirm.

Input CSV, one row per note:

    label,note
    1A4FF0300000029000000123,Moved to the vault for the weekend audit

Notes add up, so running the same file twice records them twice. If a run
stops partway, remove the rows the results file in output/ marks submitted, then
re-run.

Usage:
    uv run packages/add-package-notes-from-csv.py
    uv run packages/add-package-notes-from-csv.py --input notes.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/packages/notes"
COLUMNS = {"label", "note"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of notes (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def build_rows(notes: list[dict[str, Any]], package_ids: dict[str, int]) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops if any label is unknown or a note is blank."""
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for line, entry in enumerate(notes, start=2):  # line 1 is the header
        label, note = entry["label"].strip(), entry["note"].strip()
        if label not in package_ids:
            problems.append(f"line {line}: no package {label} that can take a note")
        elif not note:
            problems.append(f"line {line}: note is blank")
        else:
            rows.append({"id": package_ids[label], "note": note})
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of package notes")
    notes = t3.read_rows(path)
    missing = COLUMNS - set(notes[0]) if notes else COLUMNS
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The notes route lists the packages it can add notes to.
        packages = client.collect(
            "METRC_ADD_PACKAGE_NOTES_SOURCE_PACKAGES", license=license, mask=["id", "label"]
        )
        rows = build_rows(notes, {p["label"]: p["id"] for p in packages})

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/add-package-notes-results__{license}__{stamp}.csv",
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
