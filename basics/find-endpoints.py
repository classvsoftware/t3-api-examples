#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.0.1"]
# ///
"""Search the T3 API's endpoints by keyword, pick a collection, and export it.

Read-only: nothing is sent to Metrc.

The library reads the T3 OpenAPI spec at run time, so it knows every endpoint,
including new ones. client.spec.find("harvest", kind="collection") matches each
word of the query against endpoint IDs, paths, summaries and tags. With no
query, client.pick_endpoint() lists every collection and lets you type to
narrow the list. The same search works from the shell: `t3api endpoints harvest`.

Usage:
    uv run basics/find-endpoints.py
    uv run basics/find-endpoints.py --query "inactive harvests"
    uv run basics/find-endpoints.py --endpoint METRC_INACTIVE_HARVESTS --license LIC-00001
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
    parser.add_argument("-q", "--query", help="words to search endpoints for")
    parser.add_argument("-e", "--endpoint", help="collection ID or path to load (skips the search)")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def pick(client: t3.T3Client, query: str | None) -> str:
    """Return the ID (or path) of the collection the person picks."""
    if not query:
        endpoint = client.pick_endpoint(kind="collection")
    else:
        matches = client.spec.find(query, kind="collection")
        if not matches:
            sys.exit(f"No collection matches {query!r}. Try fewer words.")
        print(f"{len(matches)} collection(s) match {query!r}.")
        endpoint = t3.choose(
            "Collections",
            matches,
            ["Endpoint", "Path", "Summary"],
            lambda ep: [ep.id or "", ep.path, ep.summary],
        )
    return endpoint.id or endpoint.path


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        name = args.endpoint or pick(client, args.query)
        license = args.license or client.license or client.pick_license()
        rows = client.collect(name, license=license)

    if not rows:
        print(f"{name} returned no rows for {license}.")
        return
    print(f"Loaded {len(rows):,} rows from {name}.")
    print(f"Saved to {t3.to_csv(rows, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
