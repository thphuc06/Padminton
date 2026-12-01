"""Smoke check of a running Padminton API (and optionally the SPA).

Used by CI (test-clock guard, PA4 TR2), after each deployment, and for the test environment.

Checks:
- GET <api>/health returns 200 (polling while a sleeping Render service wakes up);
- optionally the health response reports the expected commit (the new release is live);
- the test clock is absent (404 and not in /openapi.json) or present, as expected;
- optionally GET <spa> returns 200.

Example:
  python scripts/smoke_check.py --api-url https://api.example --test-clock absent \
      --wait 600 --interval 15 --expect-commit $GITHUB_SHA --spa-url https://web.example
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

USER_AGENT = "padminton-smoke-check"


def fetch(url: str, timeout: float = 20.0) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        return 0, str(error).encode()


def wait_for_health(api_url: str, wait: int, interval: int, expect_commit: str | None) -> dict:
    deadline = time.monotonic() + wait
    attempt = 0
    while True:
        attempt += 1
        status, body = fetch(f"{api_url}/health")
        detail = f"HTTP {status}" if status else "no response"
        if status == 200:
            health = json.loads(body)
            commit = health.get("commit")
            if not expect_commit or commit == expect_commit:
                print(f"health: 200 after {attempt} attempt(s), commit={commit}")
                return health
            detail = f"HTTP 200 but commit {commit} != {expect_commit} (old release still live)"
        if time.monotonic() >= deadline:
            raise SystemExit(f"FAIL health: {detail} after {attempt} attempt(s)")
        print(f"health: {detail}; retrying in {interval}s")
        time.sleep(interval)


def check_test_clock(api_url: str, expected: str) -> None:
    status, _ = fetch(f"{api_url}/test/clock")
    openapi_status, openapi_body = fetch(f"{api_url}/openapi.json")
    if openapi_status != 200:
        raise SystemExit(f"FAIL openapi.json: HTTP {openapi_status}")
    listed = "/test/clock" in json.loads(openapi_body).get("paths", {})

    if expected == "absent":
        if status != 404 or listed:
            raise SystemExit(
                f"FAIL test clock must be absent: GET /test/clock -> {status}, "
                f"listed in openapi.json: {listed}"
            )
        print("test clock: absent (404, not in openapi.json)")
    else:
        if status != 200 or not listed:
            raise SystemExit(
                f"FAIL test clock must be present: GET /test/clock -> {status}, listed: {listed}"
            )
        print("test clock: present")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-url", required=True)
    parser.add_argument("--test-clock", choices=["absent", "present"], default="absent")
    parser.add_argument("--wait", type=int, default=0, help="seconds to wait for /health")
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--expect-commit")
    parser.add_argument("--spa-url")
    args = parser.parse_args()

    api_url = args.api_url.rstrip("/")
    wait_for_health(api_url, args.wait, args.interval, args.expect_commit)
    check_test_clock(api_url, args.test_clock)
    if args.spa_url:
        status, _ = fetch(args.spa_url)
        if status != 200:
            raise SystemExit(f"FAIL SPA {args.spa_url}: HTTP {status}")
        print("spa: 200")
    print("Smoke check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
