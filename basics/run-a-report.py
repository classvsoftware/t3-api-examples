#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Download a server-built report (XLSX or CSV) for one or more licenses.

Read-only: nothing is sent to Metrc.

A report endpoint builds a whole collection into one spreadsheet on the T3
server, which is usually quicker than collect() plus to_csv(). One call covers
up to 20 licenses. Reports return at most 50,000 rows (5,000 for super reports).
List the report endpoints with `t3api endpoints --kind report`.

With --url, it prints a link that Excel or Google Sheets can refresh from
instead of downloading. The link contains your secret key, so treat it like a
password: anyone who has it can use your key until you revoke it.

Usage:
    uv run basics/run-a-report.py
    uv run basics/run-a-report.py --report ITEMS_REPORT -l LIC-00001 -l LIC-00002 --format csv
    uv run basics/run-a-report.py -l LIC-00001 --url
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument(
        "-l",
        "--license",
        action="append",
        help="license number; repeat for several (asks if left out)",
    )
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument(
        "-r", "--report", default="ACTIVE_PACKAGES_REPORT", help="report endpoint ID"
    )
    parser.add_argument("-f", "--format", choices=["xlsx", "csv"], default="xlsx")
    parser.add_argument("-o", "--output", default="output/", help="file or folder to write")
    parser.add_argument("--url", action="store_true", help="print a spreadsheet link instead")
    return parser.parse_args()


def target(output: str, report: str, licenses: list[str], extension: str) -> Path:
    """A file path: --output itself, or a timestamped name inside the --output folder."""
    path = Path(output)
    if output.endswith("/") or path.is_dir():
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        return path / f"{report}__{'-'.join(licenses)}__{stamp}.{extension}"
    return path


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        licenses = args.license or [client.license or client.pick_license()]

        if args.url:
            # report_url() sends no request. It needs a secret key, so it fails in the sandbox.
            url = client.report_url(args.report, licenses=licenses, format=args.format)
            print("Use it in Google Sheets with =IMPORTDATA(...), or Excel's Data > From Web.")
            print("It contains your secret key: if it leaks, run `t3api keys revoke`.\n")
            print(url)
            return

        path = target(args.output, args.report, licenses, args.format)
        print(f"Building {args.report} for {', '.join(licenses)}...")
        saved = client.report(args.report, licenses=licenses, to=path)
    print(f"Saved to {saved}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
