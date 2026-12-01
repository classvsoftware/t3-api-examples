#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["t3api-utils>=2.1.0"]
# ///
"""Connect to T3 and show which credential, profile and Metrc host you're using.

Read-only: nothing is sent to Metrc.

connect() looks for a credential in this order and uses the first it finds:

  1. connect(secret_key=...) or connect(jwt=...) in your code
  2. the T3_SECRET_KEY or T3_JWT environment variable
  3. the saved profile: --profile, then T3_PROFILE, then your default profile
  4. the login flow, but only when someone is at a terminal

Scheduled jobs usually set T3_SECRET_KEY. Saved profiles come from `t3api login`
and keep their secret in your operating system's keyring.

Usage:
    uv run basics/connect-and-whoami.py
    uv run basics/connect-and-whoami.py --profile work --sandbox
"""

import argparse
import sys

import t3api_utils as t3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("-p", "--profile", help="saved t3api profile to use")
    parser.add_argument("--sandbox", action="store_true", default=None, help="use the sandbox")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    # connect() checks the credential with one whoami call before returning.
    with t3.connect(args.profile, sandbox=args.sandbox) as client:
        me = client.whoami()
        # whoami also returns credentialKey; never print or log it.
        print(f"Metrc host:      {client.hostname}")
        print(f"Metrc username:  {me.get('username')}")
        print(f"Credential:      {client.credential_kind}")
        print(f"Profile:         {client.profile.name if client.profile else '(none)'}")
        print(f"Sandbox:         {'yes' if client.sandbox else 'no'}")
        print(f"Default license: {client.license or '(none)'}")
        print(f"T3+ subscriber:  {'yes' if me.get('hasT3plus') else 'no'}")


if __name__ == "__main__":
    try:
        main()
    except t3.T3Error as exc:
        sys.exit(f"Error: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
