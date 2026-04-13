#!/usr/bin/env python3
"""Higgsfield AI automation script.

Usage:
    python higgsfield_automation.py check
"""

import os
import sys

import httpx

BASE_URL = "https://platform.higgsfield.ai"
USER_AGENT = "higgsfield-automation/1.0"


def get_api_key() -> str | None:
    """Return the API key from environment variables, or None if not set."""
    key = os.getenv("HF_KEY")
    if key:
        return key

    api_key = os.getenv("HF_API_KEY")
    api_secret = os.getenv("HF_API_SECRET")
    if api_key and api_secret:
        return f"{api_key}:{api_secret}"

    return None


def check() -> int:
    """Verify that Higgsfield is configured and the API key is accepted.

    Returns 0 on success, 1 on failure.
    """
    print("Checking Higgsfield configuration...")

    # 1. Credential check
    api_key = get_api_key()
    if not api_key:
        print(
            "FAIL  No credentials found.\n"
            "      Set HF_KEY, or set both HF_API_KEY and HF_API_SECRET."
        )
        return 1
    print(f"  OK  Credentials found (HF_KEY={'HF_KEY' in os.environ},"
          f" HF_API_KEY/SECRET={'HF_API_KEY' in os.environ})")

    # 2. Connectivity + auth check
    # POST /files/generate-upload-url is the lightest authenticated endpoint —
    # no inference is triggered and no charge is incurred.
    print(f"      Probing {BASE_URL} ...")
    try:
        response = httpx.post(
            f"{BASE_URL}/files/generate-upload-url",
            headers={
                "Authorization": f"Key {api_key}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            json={"content_type": "image/jpeg"},
            timeout=15.0,
        )
    except httpx.ProxyError as exc:
        print(f"FAIL  Proxy blocked the request: {exc}")
        return 1
    except httpx.ConnectError as exc:
        print(f"FAIL  Could not reach {BASE_URL}: {exc}")
        return 1
    except httpx.TimeoutException:
        print(f"FAIL  Request to {BASE_URL} timed out.")
        return 1

    if response.status_code == 401:
        print("FAIL  API key rejected (401 Unauthorized). Check your credentials.")
        return 1

    if response.status_code == 403:
        print("FAIL  API key forbidden (403 Forbidden). The key may lack permissions.")
        return 1

    if response.status_code in (200, 201):
        print("  OK  API key accepted — Higgsfield is reachable and working.")
        return 0

    # Any other 2xx or unexpected code — connectivity is fine, auth passed
    if response.is_success:
        print(f"  OK  API responded {response.status_code} — Higgsfield is reachable.")
        return 0

    # Non-auth server errors (5xx) mean connectivity is fine but something is wrong server-side
    print(
        f"WARN  Unexpected response {response.status_code}: "
        f"{response.text[:200]}"
    )
    print("      Credentials may be valid but the API returned an error.")
    return 1


COMMANDS = {
    "check": check,
}


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        cmds = ", ".join(COMMANDS)
        print(f"Usage: python higgsfield_automation.py <command>\nCommands: {cmds}")
        sys.exit(1)

    sys.exit(COMMANDS[sys.argv[1]]())


if __name__ == "__main__":
    main()
