# Script style guide

This guide is for anyone writing a Python script against the [T3 API](https://trackandtrace.tools/api) with [t3api-utils](https://classvsoftware.github.io/t3api-python-utils/). That includes contributors to this repository, T3 customers adapting these examples, and AI coding assistants writing new scripts. It assumes you can read Python.

Every script in this repository follows this guide. If you follow it in your own scripts, you get scripts that:

- a colleague can download and run without help
- a scheduler can run unattended
- can't change Metrc data by accident

## The rules in brief

1. **One file, one job.** A script runs on its own after it's downloaded. It has a PEP 723 header and imports nothing from other files in this repository.
2. **Runs with no arguments.** It asks for what it needs, such as a license or an input file. It also takes flags for the same things, so it can run unattended.
3. **Never changes Metrc data by surprise.** Every write is validated, summarized, and confirmed before anything is submitted.
4. **Let the library do the plumbing.** Don't hand-roll authentication, paging, retries, rate limiting, downloads or CSV flattening.
5. **Rows are plain dicts.** Use the field names the API returns. Don't model, rename or validate them.
6. **Let the server do the work.** Filter, mask, include related data and build reports on the server, not in Python.
7. **Name endpoints the way the spec does.** Use endpoint IDs for reads and paths for writes.
8. **Use the same flags everywhere:** `--profile`, `--license`, `--sandbox`, `--input`, `--output` and `--yes`.
9. **Files in, files out.** CSV goes in. CSV, JSON, XLSX or PDF comes out, in `output/`.
10. **Works in the sandbox.** Every script accepts `--sandbox`. Every write script is tried there before it touches a real license.

The rest of this guide explains each rule and why it exists. Complete templates are at the end.

## Repository layout

```
getting-started/   First run: log in, see your licenses, export something.
basics/            One short script per library concept. Read these in order.
packages/          Task scripts, grouped by the Metrc object they work on.
items/             Items and strains.
transfers/
sales/
cultivation/       Plants, plant batches and harvests.
tools/             Checks for this repository. Not examples.
output/            Created when scripts run. Git ignores it.
```

- **`basics/` teaches how the API works. The other folders do real jobs.** If a script mostly demonstrates a technique, it goes in `basics/`. If someone would run it to get work done, it goes in the folder for the Metrc object it changes or exports.
- **A task that spans areas goes with its main object.** Downloading the COA PDFs for a transfer's packages belongs in `transfers/`, because the person starts from a transfer.
- **Sample inputs sit next to their script.** `move-packages-from-csv.py` comes with `move-packages-from-csv.sample.csv`.
- **The README lists every script.** Each gets one line, plus a note saying whether it changes Metrc data.

## Naming

File names are kebab-case: `<verb>-<object>[-<qualifier>].py`. Make the object plural when the script handles many of them.

| Verb | Use it for | Example |
|---|---|---|
| `export` | Loading a collection and saving it to a file | `export-active-packages.py` |
| `report` | Downloading a report the server builds | `report-active-packages.py` |
| `download` | Saving PDFs or images | `download-manifest-pdfs.py` |
| `browse` | Opening rows in the inspector | `browse-active-items.py` |
| Metrc's own word: `create`, `adjust`, `move`, `finish`, `discontinue`, `void`, … | A write | `discontinue-items-from-csv.py` |

Add `-from-csv` to a write that's driven by an input file.

In code:

- `client` is the `T3Client`.
- `license` is a license number, a string. The library's keyword argument has the same name, so you can write `license=license`.
- `rows` is a list of API dicts. Use a plural noun when you know the type, such as `packages` or `items`.
- Endpoints and other values someone might change go in upper-case constants at the top: `ENDPOINT = "/v2/packages/change-locations"`.

## Anatomy of a script

Every script has these parts, in this order:

1. **Shebang and PEP 723 header**
2. **Module docstring**
3. **Imports**: the standard library first, then `import t3api_utils as t3`. Always use the `t3` alias, as the library's docs do.
4. **Constants**
5. **`parse_args()`**
6. **Helper functions**: ones that make no network calls come first, then ones that take `client`
7. **`main()`**, which should read top to bottom like the steps in the docstring
8. **The entry point**, with the standard error handling (see [Errors](#errors))

Keep scripts under about 150 lines. If one grows past that, it's probably doing two jobs, so split it. Don't add a `--mode` flag that switches a script between different jobs.

### The PEP 723 header

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
```

- `requires-python` is always `">=3.12"`, the minimum for t3api-utils 2.
- Set the lowest t3api-utils version that has everything the script uses, with no upper bound. Today that's `2.1.0`, or `2.3.0` for a script that uses Smart Lists (`client.smart_lists`, `t3.SmartListResolveError`).
- Add the `[tui]` extra (`"t3api-utils[tui]>=2.1.0"`) only if the script calls `t3.inspect()`.
- Add other packages only when the standard library and t3api-utils can't do the job, and say why in the docstring. Never use `requests` or `httpx` to call T3. The client does it with auth, retries and rate limiting already set up.

### The docstring

The docstring is the script's manual. `--help` prints it, so it must answer four questions:

1. What does the script do? Answer in one sentence.
2. Does it change Metrc data? Say `Read-only.`, or `Changes Metrc data:` followed by exactly what changes.
3. What input does it need? Show the CSV columns, with a two-line example.
4. How do I run it? Give one command with no arguments and one fully automated command.

```python
"""Move packages to new locations, listed in a CSV file.

Changes Metrc data: each row moves one active package. Every row is checked
against your current data first, and nothing is sent to Metrc until you confirm.

Input CSV, one row per package:

    label,location
    1A4FF0300000029000000123,Vault

If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run packages/move-packages-from-csv.py
    uv run packages/move-packages-from-csv.py --input moves.csv --license LIC-00001 --yes
"""
```

## Standard flags

| Flag | Meaning | Include it when |
|---|---|---|
| `-p`, `--profile` | Saved `t3api` profile to use | Always |
| `-l`, `--license` | License number | The script works on one license |
| `--sandbox` | Use the Metrc sandbox | Always |
| `-i`, `--input` | Input file | The script reads a file |
| `-o`, `--output` | Output file or folder, default `output/` | The script writes a file |
| `-y`, `--yes` | Submit without asking, once validation passes | The script writes to Metrc |

The short forms match the `t3api` command-line tool. Add a script-specific flag only for a value that changes from run to run. Use a constant for anything else.

Two of these flags need exact definitions:

```python
parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
parser.add_argument(
    "-o", "--output", default="output/", help="file or folder to write (default: output/)"
)
```

- **`--sandbox` must default to `None`.** If it defaults to `False`, the script passes `sandbox=False` to `connect()`, which overrides `T3_SANDBOX=1`.
- **The `--output` default keeps its trailing slash.** A path ending in `/` tells `t3.to_csv()` to put a default-named file inside that folder. Without the slash, if `output` doesn't exist yet, it would write a file called `output`.

**Anything a prompt asks for must also be settable some other way:** a flag, an environment variable or the saved profile. That's what lets the same script work for a person at a terminal and for a scheduled job.

## Connecting

```python
with t3.connect(args.profile, sandbox=args.sandbox) as client:
    license = args.license or client.license or client.pick_license()
```

That's all a script needs.

`connect()` looks for a credential in this order:

1. arguments passed to it
2. `T3_SECRET_KEY` or `T3_JWT`
3. the saved profile
4. the login flow, but only when someone is at a terminal

`client.license` comes from `T3_LICENSE` or the profile's default license, except in the sandbox. The picker returns at once when the account has only one license.

- **Always use `connect()` as a context manager.** That closes the connection pool, even when an error stops the script.
- **Never handle credentials yourself.** Don't ask for, read, store or print a Metrc password, secret key or JWT. No credential files, no `.env` files. `connect()` and `t3api login` keep secrets in the operating system's keyring.
- **Scheduled jobs** set `T3_SECRET_KEY`, plus `T3_LICENSE` or `--license`. Without a terminal, `connect()` never prompts. It raises `AuthRequired` with setup instructions instead of hanging.
- **Multiple licenses:** pass a list, as in `client.collect(ENDPOINT, license=["LIC-1", "LIC-2"])`. Every row carries its own `licenseNumber`. `client.licenses()` lists every license the account can see.

## Reading data

| You want | Use | Why |
|---|---|---|
| Every row of a collection | `client.collect("METRC_ACTIVE_PACKAGES", license=license)` | Pages load in parallel behind one rate limiter, and duplicate rows are dropped |
| Only some rows | `filter=["isOnHold__eq:true"]` | The server skips the rest, so fewer pages load |
| Only some fields | `mask=["id", "label", "item.name"]` | Responses get much smaller |
| Related records, such as lab results or source harvests | A super collection with `include=["labResults", "sourceHarvests"]` | One request instead of one per row |
| A collection too large for memory | `client.iter_rows(...)`, writing each row as it arrives | Memory use stays flat |
| A spreadsheet for a person | `client.report("ACTIVE_PACKAGES_REPORT", licenses=[license], to=path)` | The server builds the file. Limits are 50,000 rows, 5,000 for super reports |
| A spreadsheet that refreshes itself | `client.report_url(...)` | The URL contains your secret key, so treat it like a password |
| Specific packages or plants from a list of labels | `client.smart_lists.from_csv(...).resolve()` | Exact matching on the server, all or nothing |
| Rows that match a local CSV on any column | `t3.filter_rows(rows, path)` | Local, any field, dotted paths allowed |
| One object by ID | `client.get("METRC_ACTIVE_ITEMS", object_id=item_id, license=license)` | |
| A PDF or image | `client.download("/v2/transfers/manifest", to, license=..., params=...)` | Streams to disk. A failed download leaves no partial file |
| A route that isn't in the spec | `client.http` | The escape hatch. It skips the spec and parameter checks |

- **Filters** take the form `field__op:value`.
  - Strings take `contains`, `doesnotcontain`, `eq`, `neq`, `startswith` and `endswith`.
  - Numbers and dates take `lt`, `lte`, `eq`, `neq`, `gt` and `gte`.
  - Write dates in ISO 8601, such as `packagedDate__gte:2026-01-01T00:00:00.000Z`.
  - A filter on an unknown field fails with a 400 error that lists the valid fields.
- **Find endpoint IDs** with `t3api endpoints harvest --kind collection`, or `client.spec.find("harvest")`.
- **See which `include` values a super collection allows** with `client.spec.endpoint(ID, kind="collection").param("include").choices`.
- **Don't loop over `client.get(..., object_id=...)`** for many objects. Use the collection with a filter, or a super collection with `include`.
- **Leave `page_size` alone** unless you've measured a reason to change it. The exception is super collections, which take at most 50 rows per page: pass `page_size=50`.
- **Expect empty results.** They're normal, especially in the sandbox. Print a clear message and exit successfully.

## Changing Metrc data

The spec puts every write route into one of two kinds:

| Kind | Examples | Without `submit=True` | With `submit=True` |
|---|---|---|---|
| Metrc write | Adjust, move or finish packages; create items; void sales | **Dry run.** T3 checks the request's format and nothing reaches Metrc | Sent to Metrc |
| Immediate write | Smart Lists, label layouts, saved reports, item photos, secret keys | Takes effect at once | Rejected: there's no dry run |

**A dry run checks the request's format, not your data.** It catches missing fields, wrong types and a malformed body. It doesn't check that the package, location or item you named exists, or that Metrc will accept the change. That makes two things the script's job:

- **Check your data before writing.** Load the current records and translate names to IDs, as described below. This is the only check that the records exist.
- **Expect Metrc to reject some rows at submit time.** That's why `bulk()` stops at the first failure and logs every row.

`dynamic=True` also asks T3 for a route's dynamic checks, but what those cover varies by route. Treat it as an extra, never as a replacement for checking the data yourself.

### Lookups come from the route itself

Most write routes come with their own lookup endpoints. Use them rather than general collections:

| Endpoint | What it gives you | Example |
|---|---|---|
| `<route>/source-packages`, `/source-plants`, `/source-items`, `/source-tags`, … | The objects eligible for this action | `METRC_CHANGE_PACKAGE_LOCATIONS_SOURCE_PACKAGES` lists the packages that can be moved |
| `<route>/inputs` | The lookup values the action needs | `/v2/packages/change-locations/inputs` holds the locations. `/v2/packages/adjust/inputs` holds the adjustment reasons and units of measure |

They answer exactly the right question ("which packages can I move?"), and they hold IDs that a general collection may not. Active packages, for example, carry `locationName` but no location ID. Find them with `t3api endpoints source-packages` or `client.spec.find("adjust")`.

### The pattern: validate, show, confirm, submit

```python
rows = build_rows(moves, package_ids, location_ids)  # no network writes yet

result = client.bulk(
    ENDPOINT,
    rows,
    license=license,
    submit=True if args.yes else "ask",
    log_to=f"output/move-packages-results__{license}__{stamp}.csv",
)
print(result.summary())
if not result.ok:
    sys.exit(1)
```

Here's what `bulk()` does with this call:

1. It sends every row as a dry run, which checks the row's format.
2. If any row fails, it lists the failures.
3. It shows the route, the license, the counts, and "sandbox" when you're in the sandbox. Then it asks `Submit 12 row(s) to Metrc for LIC-00001? [y/n] (n)`. The default answer is no.
4. It submits the rows one at a time, in order, and stops at the first failure.
5. It writes every row's outcome to the `log_to` file.

Without a terminal, `submit="ask"` raises `NotInteractive` before sending anything. A scheduled job that forgets `--yes` fails loudly instead of quietly doing nothing.

The rules:

- **Every write goes through a validation pass the person sees before anything is submitted.**
  - For many rows, use `bulk()`.
  - For one interactive write, such as creating one item, do a dry-run `client.post()`, show what will happen, call `t3.confirm()`, then post again with `submit=True`.
- **`--yes` skips only the question, never the validation.** A scheduled job with `--yes` still submits nothing if any row is invalid.
- **Never call `client.post(..., submit=True)` in a loop.** That's what `bulk()` is for. It validates everything first, stops cleanly and logs every row.
- **Build request bodies in a function that makes no network calls.** It's easier to read and test, and to print as a preview.
- **Translate names to IDs before writing.** Write bodies take IDs, such as `id` and `locationId`, but people know labels and names. Load each lookup once and build a dict. If any CSV row names something that doesn't exist, report every such row with its line number and stop before sending anything. The dry run won't catch a bad ID, so this step is what keeps a typo out of Metrc.
- **Pass `bulk()` one dict per object.** It wraps the rows in a list for the routes that take one. For a single `client.post()` call, send the body the spec shows. Most Metrc write routes take a list, even for one object: `json=[body]`. The library warns when the shape is wrong.
- **Leave `batch_size` at 1** unless the job is large enough that request count matters. With `batch_size=50`, a failed request marks all 50 rows with the same error.
- **Make re-runs safe.** After a partial failure, running the script again should finish only what's left. Either skip rows that are already done, or rely on validation to reject them, and say which in the docstring.
- **Immediate writes have no dry run.** Use `submit="ask"` with `bulk()` so a person confirms, or `t3.confirm()` before a single call.
- **Always pass `log_to=` to `bulk()`.** The results file is the record of what changed. It's written even when a run stops partway, on an error or Ctrl-C, so it shows which rows went through.
- **Exit with code 1 if any row failed or was invalid.**
- **Never retry a write yourself.** The library already retries the cases that are safe to retry, and never repeats a write that might have reached Metrc.

## Input files

- **Use CSV with a header row.** Read it with `t3.read_rows(path)`, which also reads TSV, JSON and JSON Lines. CSV values come back as strings, so convert them explicitly: `float(row["quantity"])`.
- **Name columns after the API's field names when a column maps straight to one,** such as `label` or `quantity`. Otherwise, use a plain lowercase name and explain it in the docstring.
- **Check the whole file before writing anything.** Look for missing columns, blank required values, values that don't parse, and duplicates. Report every problem with its line number, then stop. Each row from `t3.read_rows()` carries it as `row.line`, which stays right when the file has blank lines or a value that spans lines.
- **Take the path from `--input`, or ask with `t3.pick_file()`.** The picker lists CSV and JSON files in the current folder, newest first.
- **Ship a `.sample.csv` next to the script** with the same rows as the docstring example.
- **Use `t3.filter_rows(rows, path, on_unmatched=...)` to match rows on other fields.** Use `"error"` in write scripts, where a typo should stop the run, and `"warn"` in exports.

## Output files

- **Write to `output/` in the current folder,** unless `--output` says otherwise.
- **For exports, pass the folder:** `t3.to_csv(rows, args.output)` with the default `"output/"`. The library names the file `<dataModel>__<license>__<YYYY-MM-DDTHH-MM-SS>.csv`, so runs never overwrite each other and files sort by time. It also creates missing folders.
- **Pass `name=` when the rows have no `dataModel`,** such as rows you built yourself, license lists or search hits: `t3.to_csv(rows, args.output, name="lab-results")`. The license part of the name is the rows' license when they share one, `multiple` when they hold several, and left out when they have none.
- **Name other files the same way:** `<what>__<license>__<timestamp>.<ext>`, such as `output/move-packages-results__LIC-00001__2026-11-23T14-05-09.csv`.
- **Write CSV with `t3.to_csv()`.** It flattens nested fields into dotted columns and adds the byte-order mark Excel needs. Use `t3.to_json()` when the nesting matters.
- **Save PDFs and images with `client.download()`,** named after what a person would search for, such as the manifest number or package label.
- **Finish by printing what was written and where.**
- **Never overwrite the input file.**

## Prompts and messages

Prompt only through the library's helpers:

| Helper | Asks for |
|---|---|
| `client.pick_license()` | A license |
| `t3.pick_file()` | An input file |
| `t3.choose(title, items, columns, render)` | One item from a numbered table |
| `t3.ask(question, default=..., parse=float)` | A value. It asks again until `parse` succeeds |
| `t3.confirm(question)` | Yes or no. The default is no |

They look the same as the library's pickers, and when no one is at the terminal they raise `NotInteractive` instead of hanging. Don't call `input()`.

- **Ask only for what flags, environment variables and the profile didn't supply.**
- **Make "No" the default** for any question that leads to a write. `t3.confirm()` already does.
- **Keep messages short.** Use `print()` with plain sentences, and counts with thousands separators: `f"{len(rows):,}"`. Progress bars come from the library automatically.
- **Don't dump rows or JSON to the screen** unless that's the point of the script. For browsing, use `t3.inspect()`, which needs the `[tui]` extra.

## The sandbox

The Metrc sandbox is a separate copy of Metrc with test data, made for trying things safely. T3 swaps your normal credential for a sandbox one, so there's nothing extra to set up:

```python
with t3.connect(args.profile, sandbox=args.sandbox) as client:  # --sandbox, or T3_SANDBOX=1
    ...
```

- **Licenses, permissions and data all differ from production.** The hostname differs too: for example, `sandbox-me.metrc.com` instead of `me.metrc.com`. Sandbox licenses have their own numbers, such as `SF-SBX-1-101`.
- **The library guards against using the wrong license.** In the sandbox it ignores `T3_LICENSE` and the profile's default license, so the standard license line asks you to pick a sandbox license. It also warns when a call names a license the sandbox doesn't have. That matters because the sandbox answers with an empty result, not an error.
- **`client.sandbox` and `client.hostname` tell you where you are.** `bulk(submit="ask")` says "sandbox" when it asks.
- **`T3_SANDBOX=1` points any script at the sandbox without editing it.** So does `t3api --sandbox` for the command-line tool.
- **Your Metrc account needs sandbox access.** Without it, `connect(sandbox=True)` fails with a 400 error.
- **Try every write script with `--sandbox` before using it on a real license.** In the sandbox, a submit really runs, against test data.
- **Sandbox licenses start with little data.** A typical set has some plants, plant batches, harvests, strains and unused tags, but no packages or transfers. Some sandbox licenses can't open some areas at all and get a 403 error. Scripts must handle empty collections cleanly, and sandbox demos should start from data that exists.
- **`client.report_url()` doesn't work in the sandbox.** It needs a secret key, and sandbox sessions use a JWT.

## Errors

End every script with this block:

```python
if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
```

With this block, an operator sees one clear message, including the library's hint on what to do, instead of a traceback. Real bugs, which aren't `T3Error`s, still show a full traceback.

- **Two errors need a word to the operator, and their messages already give it.**
  - `t3.UnknownLicense`: the license number isn't one the login has, usually a typo. It's raised before anything is sent.
  - `t3.NetworkError`: a request got no response. On a write, the message says the change may have gone through, so check Metrc before running the script again.
- **Catch specific errors only where you can do something useful.** For example, catch `t3.SmartListResolveError` to print each label that didn't match, or `t3.NotFound` when looking up one object.
- **Stop on bad input with `sys.exit("message")`,** after collecting every problem. Raise exceptions for bugs.
- **Never catch an error and carry on silently.**
- **Debug with `T3_LOG_HTTP=1 uv run script.py`.** It logs every request and response, with secrets masked.
- **Exit codes:** 0 for success, including "nothing to do". 1 for an error or any failed row. 130 for Ctrl-C. These match the `t3api` command-line tool.

## Comments

- **Comment what the code can't say:** facts about Metrc and T3, why a step exists, and anything surprising. For example: `# Active packages carry locationName but no ID; the move route's inputs have the IDs.`
- **Don't narrate Python.** No `# loop over the rows`, and no banner boxes.
- **`main()` may carry short numbered comments** that match the steps in the docstring.
- **No commented-out code, debugging prints or TODOs** in a published script.

## Code style

- **Python 3.12 or later, with type hints on every function signature.**
- **Format and lint with `uvx ruff format` and `uvx ruff check`,** using the settings in this repository's `ruff.toml`.
- **API data stays in plain dicts.** Use `row["field"]` for fields that must be there, so a missing one fails loudly, and `row.get("field")` for fields that may be missing. Fields get added to Metrc data over time, so don't write TypedDicts or classes for API responses.
- **Use f-strings, `pathlib.Path`, and ISO dates from `datetime.date.today().isoformat()`.**

## Things we don't do

| Don't | Do instead |
|---|---|
| Copy a script to change one parameter | Make the parameter a flag, or show the variation in `basics/` |
| Call T3 with `httpx` or `requests` and build auth headers by hand | Use `client.get()` / `client.post()` / `client.download()`, or `client.http` for routes missing from the spec |
| Reach into private attributes such as `client._something` | Use the public API. If it's missing something, open an issue on t3api-utils |
| Submit in a loop, one `post(..., submit=True)` at a time | Use `client.bulk()` |
| Submit without a validation pass the person saw | Use `bulk(submit="ask")`, or dry run, confirm, submit |
| Hardcode license numbers, credentials or absolute paths | Use flags, the profile, `connect()` and relative paths |
| Leave commented-out code, a stale usage line or debugging prints | Delete them. Git keeps history |
| Write files outside `output/` | Write to `output/`, or wherever `--output` says |

## Before you open a pull request

- [ ] `uv run path/to/script.py --help` prints the docstring.
- [ ] With no arguments at a terminal, it asks only for what it needs.
- [ ] With every flag set, it runs without prompting: `uv run path/to/script.py <flags> < /dev/null`.
- [ ] It works with `--sandbox`. For a write script, both `--sandbox --yes` and answering "No" at the prompt behave correctly. Answering "No" must submit nothing.
- [ ] If it reads a file, the sample file is present and matches the docstring.
- [ ] `uv run tools/check-scripts.py` passes. It checks headers, docstrings, `--help`, endpoint names, sample files, the README listing and ruff.
- [ ] It's listed in `README.md`.

## Templates

### Read-only script

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Export every active package for one license to a CSV file.

Read-only: nothing is sent to Metrc.

Usage:
    uv run packages/export-active-packages.py
    uv run packages/export-active-packages.py --license LIC-00001 --output packages.csv
"""

import argparse
import sys

import t3api_utils as t3

ENDPOINT = "METRC_ACTIVE_PACKAGES"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-o", "--output", default="output/", help="CSV file or folder to write")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()
        packages = client.collect(ENDPOINT, license=license)

    if not packages:
        print(f"No active packages for {license}.")
        return
    print(f"Saved {len(packages):,} packages to {t3.to_csv(packages, args.output)}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
```

### Write script driven by a CSV

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Move packages to new locations, listed in a CSV file.

Changes Metrc data: each row moves one active package. Every row is checked
against your current data first, and nothing is sent to Metrc until you confirm.

Input CSV, one row per package:

    label,location
    1A4FF0300000029000000123,Vault

If a run stops partway, remove the rows the results file in output/ marks
submitted, then re-run.

Usage:
    uv run packages/move-packages-from-csv.py
    uv run packages/move-packages-from-csv.py --input moves.csv --license LIC-00001 --yes
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import t3api_utils as t3

ENDPOINT = "/v2/packages/change-locations"
COLUMNS = {"label", "location"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    parser.add_argument("-i", "--input", type=Path, help="CSV of moves (asks if left out)")
    parser.add_argument("-y", "--yes", action="store_true", help="submit without asking")
    return parser.parse_args()


def read_moves(path: Path) -> list[t3.Row]:
    """Read the CSV and stop if it's missing a column."""
    moves = t3.read_rows(path)
    missing = COLUMNS - set(moves[0]) if moves else COLUMNS
    if missing:
        sys.exit(f"{path} needs column(s): {', '.join(sorted(missing))}")
    return moves


def build_rows(
    moves: list[t3.Row],
    package_ids: dict[str, int],
    location_ids: dict[str, int],
) -> list[dict[str, Any]]:
    """Turn CSV rows into request bodies. Stops if any label or location is unknown."""
    today = date.today().isoformat()
    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for move in moves:
        label, location = move["label"].strip(), move["location"].strip()
        missing = []
        if label not in package_ids:
            missing.append(f"no movable package {label}")
        if location not in location_ids:
            missing.append(f"no location named {location!r}")
        if missing:
            problems.append(f"line {move.line}: {'; '.join(missing)}")
            continue
        rows.append(
            {"id": package_ids[label], "locationId": location_ids[location], "actualDate": today}
        )
    if problems:
        sys.exit("Fix these rows and run again:\n  " + "\n  ".join(problems))
    return rows


def main() -> None:
    args = parse_args()
    moves = read_moves(args.input or t3.pick_file(title="CSV of package moves"))

    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        # The move route lists the packages it can move, and its inputs hold the location IDs.
        packages = client.collect(
            "METRC_CHANGE_PACKAGE_LOCATIONS_SOURCE_PACKAGES", license=license, mask=["id", "label"]
        )
        locations = client.get(f"{ENDPOINT}/inputs", license=license)["locations"]
        rows = build_rows(
            moves,
            package_ids={p["label"]: p["id"] for p in packages},
            location_ids={loc["name"]: loc["id"] for loc in locations},
        )

        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        result = client.bulk(
            ENDPOINT,
            rows,
            license=license,
            submit=True if args.yes else "ask",
            log_to=f"output/move-packages-results__{license}__{stamp}.csv",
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
```

### One interactive write

```python
body = {"name": name, "productCategoryId": category_id, "unitOfMeasureId": uom_id}

# Dry run first. A rejected body raises t3.ValidationError with the server's reason.
client.post("/v2/items/create", license=license, json=[body])

if args.yes or t3.confirm(f"Create the item {name!r} in Metrc?"):
    client.post("/v2/items/create", license=license, json=[body], submit=True)
    print(f"Created {name!r}.")
```
