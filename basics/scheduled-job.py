#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Export active packages for every license, unattended: a template for scheduled jobs.

Read-only: nothing is sent to Metrc.

A scheduled job has no one to answer prompts, so it gets everything from the
environment and flags, never asks, and reports success or failure through its
exit code: 0 when every license exported, 1 when any failed. connect() with
interactive=False never prompts; without a credential it fails at once with
setup instructions.

Set T3_SECRET_KEY to a secret key (create one with `t3api keys create`). Without
-l, the job exports every license the key can see.

cron, every day at 06:00 (add both lines with `crontab -e`):

    T3_SECRET_KEY=your-secret-key
    0 6 * * * cd ~/t3-api-examples && uv run basics/scheduled-job.py >> output/job.log 2>&1

GitHub Actions, with the key stored as a repository secret:

    - uses: astral-sh/setup-uv@v6
    - run: uv run basics/scheduled-job.py
      env:
        T3_SECRET_KEY: ${{ secrets.T3_SECRET_KEY }}

Usage:
    uv run basics/scheduled-job.py
    T3_SECRET_KEY=... uv run basics/scheduled-job.py -l LIC-00001 -l LIC-00002 --output exports/
"""

import argparse
import sys
from datetime import datetime

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_PACKAGES"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument(
        "-l",
        "--license",
        action="append",
        help="license to export; repeat for several (default: all)",
    )
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="folder to write (end it with /)")
    return parser.parse_args()


def log(message: str) -> None:
    """Timestamped lines, so a job log shows when each step ran."""
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}", flush=True)


def main() -> None:
    args = parse_args()
    failures = 0
    with t3.connect(args.profile, sandbox=args.sandbox, interactive=False) as client:
        known = [x["licenseNumber"] for x in client.licenses()]
        licenses = args.license or ([client.license] if client.license else known)
        log(f"Exporting {ENDPOINT} for {len(licenses)} license(s) from {client.hostname}.")
        for license in licenses:
            # A mistyped license number can come back as another license's rows, labeled
            # with the typo, so check every license against the credential's own first.
            if license not in known:
                failures += 1
                log(f"FAILED {license}: not one of this credential's licenses")
                continue
            # One license failing shouldn't stop the others, but it must fail the job.
            try:
                rows = client.collect(ENDPOINT, license=license)
            except t3.APIError as exc:
                failures += 1
                log(f"FAILED {license}: {exc}")
                continue
            if rows:
                log(f"{license}: {len(rows):,} rows -> {t3.to_csv(rows, args.output)}")
            else:
                log(f"{license}: no rows")

    log(f"Done. {len(licenses) - failures} of {len(licenses)} license(s) exported.")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
