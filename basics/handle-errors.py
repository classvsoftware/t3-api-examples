#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Make six common mistakes on purpose, and show the error each one raises.

Read-only: nothing is sent to Metrc. One step sends a deliberately broken dry
run, which T3 rejects before Metrc ever sees it.

Every error the library raises is a t3.T3Error:

    T3Error
    ├── AuthRequired      no credential, and no terminal to log in from
    ├── NotInteractive    a prompt with no terminal to ask in
    ├── SpecError         caught before sending: a missing parameter, a wrong kind
    │   └── UnknownEndpoint
    ├── UnknownLicense    a license this login doesn't have, caught before sending
    ├── NetworkError      no response after retries; .maybe_sent says if it went out
    └── APIError          the server said no: .status_code .detail .errors .hint
        ├── AuthError        401, 403
        ├── NotFound         404
        ├── ValidationError  400, 422
        ├── RateLimited      429, after retries
        └── ServerError      5xx

To see every request and response (secrets masked), run with T3_LOG_HTTP=1.

Usage:
    uv run basics/handle-errors.py
    T3_LOG_HTTP=1 uv run basics/handle-errors.py --license LIC-00001
"""

import argparse
import sys
from collections.abc import Callable
from typing import Any

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("-l", "--license", help="license number (asks if left out)")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    return parser.parse_args()


def attempt(title: str, call: Callable[[], Any]) -> None:
    """Run one mistake and describe the error it raised."""
    print(f"\n{title}")
    try:
        call()
        print("  No error (unexpected).")
    except t3.UnknownEndpoint as exc:
        # Raised before any request is sent, with the closest real names.
        print(f"  UnknownEndpoint. Did you mean: {', '.join(exc.suggestions or [])}?")
    except t3.SpecError as exc:
        # Also raised before sending, so fixing it never risks a duplicate write.
        print(f"  {type(exc).__name__}: {exc}")
    except t3.UnknownLicense as exc:
        # Checked against the login's licenses before sending; .known lists them.
        print(f"  UnknownLicense: {exc}")
    except t3.NotFound as exc:
        print(f"  NotFound ({exc.status_code}): {exc.detail or exc}")
    except t3.ValidationError as exc:
        # .detail is the server's explanation; .errors lists per-field problems, if any.
        print(f"  ValidationError ({exc.status_code}, {exc.code}): {(exc.detail or '')[:200]}")
        for problem in exc.errors:
            print(f"    - {problem}")


def main() -> None:
    args = parse_args()
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        license = args.license or client.license or client.pick_license()

        misspelled = "METRC_ACTIVE_PACKGES"  # missing an A, on purpose
        attempt(
            "1. A typo in an endpoint ID",
            lambda: client.collect(misspelled, license=license),
        )
        attempt(
            "2. Leaving out a required parameter (package history needs packageId)",
            lambda: client.collect("METRC_PACKAGE_HISTORY", license=license),
        )
        attempt(
            "3. Filtering on a field the collection doesn't have",
            lambda: client.collect(
                "METRC_ACTIVE_PACKAGES", license=license, filter=["colour__eq:red"]
            ),
        )
        attempt(
            "4. Asking for an object that doesn't exist",
            lambda: client.get("METRC_ACTIVE_PACKAGES", object_id=1, license=license),
        )
        attempt(
            "5. A write body that's missing required fields (a dry run)",
            lambda: client.post("/v2/packages/change-locations", license=license, json=[{}]),
        )
        attempt(
            "6. A license number with a typo (one digit too many)",
            lambda: client.collect("METRC_ACTIVE_PACKAGES", license=license + "0", mask=["id"]),
        )

    print("\nOther errors you may meet: AuthError (a revoked key: run `t3api login`),")
    print("RateLimited (lower connect(rate_limit=...)), ServerError (try again later;")
    print("writes are never retried automatically, in case the first one reached Metrc),")
    print("NetworkError (no response; after a write, check Metrc before running it again).")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
