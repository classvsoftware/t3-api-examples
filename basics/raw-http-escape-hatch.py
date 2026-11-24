#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Call the T3 API through client.http, the raw escape hatch, and see what changes.

Read-only: nothing is sent to Metrc.

client.http is the httpx2 client underneath T3Client. Authentication, the base
URL, retries, rate limiting and logging are already set up. What it skips is
everything that comes from the spec: endpoint names, parameter checks, the
default license, paging, and turning errors into exceptions. A 400 comes back
as a response for you to check.

Use it only for a route the published spec doesn't list yet, or when you need
the raw response (headers, status). For everything else, client.get() and
client.collect() are shorter and safer.

Usage:
    uv run basics/raw-http-escape-hatch.py
    uv run basics/raw-http-escape-hatch.py --path /v2/items --license LIC-00001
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
    parser.add_argument("--path", default="/v2/packages/active", help="API path to call")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # 1. One page, by hand. Query parameters use the API's own names (licenseNumber,
        #    pageSize), not the Python names collect() takes, and nothing is checked first.
        response = client.http.get(args.path, params={"licenseNumber": license, "pageSize": 5})
        print(f"GET {response.request.url.path} -> HTTP {response.status_code}")
        if response.status_code != 200:
            sys.exit(f"Error: {response.text[:300]}")
        body = response.json()
        print(f"  page {body.get('page')} of {body.get('totalPages')}; {body.get('total')} rows")
        print(f"  this page has {len(body.get('data', []))} rows; collect() would fetch every page")

        # 2. Errors don't raise. A filter on a field that doesn't exist comes back as a 400
        #    response, where client.collect() would raise t3.ValidationError.
        bad = client.http.get(
            args.path, params={"licenseNumber": license, "filter": "colour__eq:red"}
        )
        print(f"\nGET with a bad filter -> HTTP {bad.status_code} (no exception)")
        if bad.headers.get("content-type", "").startswith("application/problem+json"):
            print(f"  detail: {bad.json().get('detail', '')[:160]}")
        else:
            print(f"  body: {bad.text[:160]}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
