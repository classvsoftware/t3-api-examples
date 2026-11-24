#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""List what your Metrc login is allowed to do on one license, one page at a time.

Read-only: nothing is sent to Metrc.

Metrc groups permissions by view (a page of the Metrc web app, such as
packages or sales/receipts). /v2/permissions/views lists the views for a
license, and /v2/permissions lists what you can do in one of them. Check this
when a write fails with a 403.

Usage:
    uv run basics/check-permissions.py
    uv run basics/check-permissions.py --license LIC-00001 --view packages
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
    parser.add_argument("--view", help="permission view, such as packages (asks if left out)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        views = client.get("/v2/permissions/views", license=license)
        if args.view and args.view not in views:
            sys.exit(f"{args.view!r} isn't a view on {license}. Views: {', '.join(views)}")
        view = args.view or t3.choose("Permission views", views, ["View"], lambda v: [v])
        permissions = client.get("/v2/permissions", license=license, params={"view": view})

    print(f"{len(permissions)} permission(s) in {view!r} on {license}:")
    for permission in permissions:
        print(f"  {permission}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
