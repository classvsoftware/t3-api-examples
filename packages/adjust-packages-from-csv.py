#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Adjust package quantities up or down, listed in a CSV file.

Changes Metrc data: each row adjusts one active package's quantity. Every row is
checked against your current data first, and nothing is sent to Metrc until you
confirm.

Input CSV, one row per package. quantity is the change in the package's own unit,
negative to reduce. reason must match one of the license's adjustment reasons (the
script lists them if not). date is optional and defaults to today. Each package
may appear once.

    label,quantity,reason,note,date
    1A4FF0300000029000000123,-2.5,Drying,Moisture loss after curing,

Adjustments add up, so running the same file twice adjusts twice. If a run stops
partway, remove the rows the results file in output/ marks submitted, then re-run.

Usage:
    uv run packages/adjust-packages-from-csv.py
    uv run packages/adjust-packages-from-csv.py --input adjust.csv --license LIC-00001 --yes
"""

import argparse
import html
import sys
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/packages/adjust"
SOURCES = "METRC_ADJUST_PACKAGES_SOURCE_PACKAGES"
SOURCE_FIELDS = "id,label,quantity,unitOfMeasureId,unitOfMeasureAbbreviation"
COLUMNS = {"label", "quantity", "reason", "note"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of adjustments (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def parse(convert: Callable[[str], Any], text: str) -> Any:
    """convert(text), or None if the text doesn't parse."""
    try:
        return convert(text)
    except ValueError:
        return None


def build_rows(
    adjustments: list[dict[str, Any]],
    packages: dict[str, dict[str, Any]],
    reasons: dict[str, int],
    unit_names: dict[int, str],
) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops if any row can't be used."""
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    seen: set[str] = set()
    for line, adj in enumerate(adjustments, start=2):  # line 1 is the header
        label, reason, note = adj["label"].strip(), adj["reason"].strip(), adj["note"].strip()
        when = (adj.get("date") or "").strip() or date.today().isoformat()
        package, change = packages.get(label), parse(float, adj["quantity"])
        issues = [] if package else [f"no adjustable package {label}"]
        if label in seen:
            issues.append(f"{label} is listed twice; combine the rows")
        seen.add(label)
        if reason not in reasons:
            issues.append(f"unknown reason {reason!r}")
        if not note:
            issues.append("note is blank")
        if not change:
            issues.append(f"quantity {adj['quantity']!r} must be a number other than 0")
        if parse(date.fromisoformat, when) is None:
            issues.append(f"date {when!r} isn't YYYY-MM-DD")
        if package and change and package["quantity"] + change < 0:
            issues.append(f"would leave {package['quantity'] + change:g}, below zero")
        if issues or package is None or change is None:
            problems.append(f"line {line}: {'; '.join(issues)}")
            continue
        unit = unit_names.get(package["unitOfMeasureId"], package["unitOfMeasureAbbreviation"])
        rows.append(
            {
                "id": package["id"],
                "currentQuantity": package["quantity"],
                "currentQuantityUom": unit,
                "adjustmentQuantity": change,
                "adjustmentUnitOfMeasureId": package["unitOfMeasureId"],
                # Round away float noise such as 0.30000000000000004.
                "newQuantity": round(package["quantity"] + change, 6),
                "newQuantityUom": unit,
                "adjustmentReasonId": reasons[reason],
                "reasonNote": note,
                "adjustmentDate": when,
            }
        )
    if problems:
        if any("unknown reason" in p for p in problems):
            problems.append("valid reasons: " + ", ".join(sorted(reasons)))
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    path = args.input or t3.pick_file(title="CSV of adjustments")
    adjustments = t3.read_rows(path)
    if missing := COLUMNS - set(adjustments[0] if adjustments else {}):
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The adjust route lists the packages it can adjust; its inputs hold reasons and units.
        packages = client.collect(SOURCES, license=license, mask=SOURCE_FIELDS)
        inputs = client.get(f"{ENDPOINT}/inputs", license=license)
        # Reason names arrive HTML-escaped ("R&amp;D Sample"), so unescape them to match the CSV.
        reasons = {
            html.unescape(r["name"]): r["id"]
            for r in inputs["actionReasons"]
            if r.get("forPackageAdjustments")
        }
        rows = build_rows(
            adjustments,
            packages={p["label"]: p for p in packages},
            reasons=reasons,
            unit_names={u["id"]: u["name"] for u in inputs["unitsOfMeasure"]},
        )

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/adjust-packages-results__{license}__{stamp}.csv",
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
