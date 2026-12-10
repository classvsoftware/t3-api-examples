#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.3.0"]
# ///
"""Turn a column of tag labels into full package records with a T3 Smart List.

Read-only for Metrc: nothing is sent to Metrc. It does create a Smart List in
your T3 account, after asking, unless you pass --list-id to use an existing one.

A Smart List is a list of handles (usually Metrc tag labels) kept on the T3
server. Resolving it returns the objects the handles stand for, matched
exactly on the server: by label for packages, plants and tags, by name for
items and strains. Resolving is all or nothing: if any label matches no
object, or several, nothing comes back and the script lists the problems.

Input CSV, one label per row:

    label
    1A4FF0300000029000000123

Usage:
    uv run basics/smart-lists.py
    uv run basics/smart-lists.py --input labels.csv --license LIC-00001 --name "Vault count" --yes
    uv run basics/smart-lists.py --list-id 3f2c... --license LIC-00001
"""

import argparse
import sys
from pathlib import Path

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of labels (asks if left out)")
    parser.add_argument("-c", "--column", default="label", help="column holding the labels")
    parser.add_argument("-n", "--name", help="name for the new Smart List (default: the file name)")
    parser.add_argument("--list-id", help="resolve this Smart List instead of creating one")
    parser.add_argument(
        "-e", "--endpoint", default="METRC_ACTIVE_PACKAGES", help="collection to resolve against"
    )
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    parser.add_argument("-y", "--yes", action="store_true", help="create the list without asking")
    return parser.parse_args()


def count_labels(path: Path, column: str) -> int:
    """How many non-blank labels the file has. Stops if the column is missing."""
    rows = t3.read_rows(path)
    if rows and column not in rows[0]:
        sys.exit(f"{path} has no {column!r} column. Columns: {', '.join(rows[0])}")
    return sum(1 for row in rows if str(row.get(column) or "").strip())


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        if args.list_id:
            smart_list = client.smart_lists.get(args.list_id)
        else:
            path = args.input or t3.pick_file(title="CSV of labels")
            name = args.name or path.stem
            count = count_labels(path, args.column)
            # Creating a Smart List takes effect at once in T3: there's no dry run, so ask first.
            question = f"Create a Smart List {name!r} with {count:,} label(s) for {license}?"
            if not (args.yes or t3.confirm(question)):
                print("Nothing created.")
                return
            smart_list = client.smart_lists.from_csv(
                path, args.column, name=name, license=license, endpoint=args.endpoint
            )
            print(f"Created Smart List {smart_list.name!r} ({smart_list.id}).")

        try:
            rows = smart_list.resolve(args.endpoint)
        except t3.SmartListResolveError as exc:
            print("These labels didn't resolve, so nothing was returned:")
            for problem in exc.errors:
                print(
                    f"  {problem['handle']}: {problem['reason']} ({problem['matchCount']} matches)"
                )
            sys.exit(1)

    if not rows:
        print("The Smart List is empty.")
        return
    print(f"Resolved {len(rows):,} record(s). Saved to {t3.to_csv(rows, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
