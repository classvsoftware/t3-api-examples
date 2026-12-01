#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Record plant waste listed in a CSV file.

Changes Metrc data: each row records one waste entry against one plant. Every
row is checked against your current data first, and nothing is sent to Metrc
until you confirm. Try it with --sandbox first.

Input CSV, one row per waste entry. unit is an abbreviation such as g or lb;
method and reason are the names Metrc shows; wasteReasonNote is required for
reasons that need one:

    label,wasteWeight,unit,method,reason,wasteReasonNote,materialMixed
    1A4FF0200000029000000123,12.5,g,Compost,Trimming,Fan leaves,Soil

Waste entries add up, so running the same file twice records them twice. If a run
stops partway, remove the rows the results file in output/ marks submitted, then
re-run.

Usage:
    uv run cultivation/record-plant-waste-from-csv.py --sandbox
    uv run cultivation/record-plant-waste-from-csv.py --input waste.csv --license LIC-00001 --yes
"""

import argparse
import html
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/plants/waste/record"
COLUMNS = {"label", "wasteWeight", "unit", "method", "reason", "wasteReasonNote", "materialMixed"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of waste entries (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_waste(path: Path) -> list[t3.Row]:
    """Read the CSV and stop if it's missing a column."""
    rows = t3.read_rows(path)
    missing = COLUMNS - set(rows[0]) if rows else COLUMNS
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")
    # Strip spaces from every value, keeping each row's line number.
    return [t3.Row({k: (v or "").strip() for k, v in row.items()}, line=row.line) for row in rows]


def build_rows(
    entries: list[t3.Row], plant_ids: dict[str, int], inputs: dict[str, Any]
) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops on any unknown name or bad number."""
    # Metrc's names can contain HTML entities ("Made Unusable &amp; Recognizable").
    methods = {html.unescape(m["name"]).lower(): m["id"] for m in inputs["plantWasteMethods"]}
    reasons = {
        html.unescape(r["name"]).lower(): r
        for r in inputs["actionReasons"]
        if r["forMaturePlantWaste"]
    }
    units = {u["abbreviation"].lower(): u["id"] for u in inputs["unitsOfWeight"]}
    rows, problems = [], []
    for entry in entries:
        reason = reasons.get(entry["reason"].lower())
        try:
            weight = float(entry["wasteWeight"])
        except ValueError:
            weight = 0.0
        checks = {
            f"no plant {entry['label']} can record waste": entry["label"] not in plant_ids,
            "wasteWeight must be a number above 0": weight <= 0,
            f"unit must be one of {', '.join(units)}": entry["unit"].lower() not in units,
            f"no waste method {entry['method']!r}": entry["method"].lower() not in methods,
            f"no plant waste reason {entry['reason']!r}": reason is None,
            "this reason needs a wasteReasonNote": bool(
                reason and reason["requiresNote"] and not entry["wasteReasonNote"]
            ),
        }
        if found := [message for message, failed in checks.items() if failed]:
            problems.append(f"line {entry.line}: {'; '.join(found)}")
            continue
        rows.append(
            {
                "plants": [{"id": plant_ids[entry["label"]]}],
                "wasteWeight": weight,
                "wasteUnitOfMeasureId": units[entry["unit"].lower()],
                "plantWasteMethodId": methods[entry["method"].lower()],
                "wasteReasonId": reason["id"],
                "wasteReasonNote": entry["wasteReasonNote"],
                "materialMixed": entry["materialMixed"],
                "actualDate": date.today().isoformat(),
            }
        )
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    entries = read_waste(args.input or t3.pick_file(title="CSV of plant waste"))

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        # The route lists the plants it accepts, and its inputs hold the methods, reasons and units.
        plants = client.collect(f"{ENDPOINT}/source-plants", license=license, mask=["id", "label"])
        inputs = client.get(f"{ENDPOINT}/inputs", license=license)
        rows = build_rows(entries, {p["label"]: p["id"] for p in plants}, inputs)

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/plant-waste-results__{license}__{stamp}.csv",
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
