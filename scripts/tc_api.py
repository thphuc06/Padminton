"""Call the Padminton API as a test account, for the system test cases (PA4 Section 2.5).

Many test case steps say "send the same request directly to the API with Player B's token".
This helper logs in a test account of PA4 Table 2.5c through Supabase Auth and sends one
request, printing the HTTP status and the JSON body. It also sets the test clock.

Run it from src/backend, so it uses the backend environment and the local .env:

    uv run --env-file ../../.env python ../../scripts/tc_api.py clock 2026-12-16T10:30:00
    uv run --env-file ../../.env python ../../scripts/tc_api.py clock          # read it
    uv run --env-file ../../.env python ../../scripts/tc_api.py clock --reset  # real time
    uv run --env-file ../../.env python ../../scripts/tc_api.py ids            # court IDs
    uv run --env-file ../../.env python ../../scripts/tc_api.py --as playerb \
        PUT /booking-attempts/new '{"court_id": 2, "start": "2026-12-16T19:00:00+07:00",
                                    "end": "2026-12-16T21:00:00+07:00"}'

The leading slash of a path is optional (Git Bash rewrites /path).
`--as` takes playera ... playerf, admin1, admin2 or guest (no token). A path segment "new"
becomes a fresh UUID (operation IDs). Times without an offset are read as Asia/Ho_Chi_Minh.

Environment (.env of the local stack): SUPABASE_URL, SUPABASE_ANON_KEY, TEST_PLAYER_PASSWORD,
TEST_ADMIN_PASSWORD; API_BASE_URL (default http://localhost:8000). Passwords and tokens are
never printed. Only a local API is called unless --api is given explicitly.
"""

import argparse
import json
import os
import sys
import uuid
from urllib.parse import urlparse

import httpx

ACCOUNTS = {f"player{c}": f"player{c}@padminton.vn" for c in "abcdef"} | {
    "admin1": "admin1@padminton.vn",
    "admin2": "admin2@padminton.vn",
}
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


def env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"{name} is not set: run with --env-file ../../.env from src/backend")
    return value


def token_for(who: str) -> str | None:
    if who == "guest":
        return None
    if who not in ACCOUNTS:
        raise SystemExit(f"unknown account {who!r}: use {', '.join([*ACCOUNTS, 'guest'])}")
    password = env("TEST_ADMIN_PASSWORD" if who.startswith("admin") else "TEST_PLAYER_PASSWORD")
    response = httpx.post(
        env("SUPABASE_URL").rstrip("/") + "/auth/v1/token?grant_type=password",
        headers={"apikey": env("SUPABASE_ANON_KEY")},
        json={"email": ACCOUNTS[who], "password": password},
        timeout=30,
    )
    if response.status_code != 200:
        raise SystemExit(f"log-in of {ACCOUNTS[who]} failed: HTTP {response.status_code}")
    return response.json()["access_token"]


def with_offset(value: str) -> str:
    """2026-12-16T10:30:00 -> 2026-12-16T10:30:00+07:00 (business time zone, BR-02)."""
    has_offset = value.endswith("Z") or "+" in value[10:] or value[10:].count("-") > 0
    return value if has_offset else value + "+07:00"


def show(response: httpx.Response) -> None:
    print(f"HTTP {response.status_code} {response.request.method} {response.request.url.path}")
    if response.content:
        try:
            print(json.dumps(response.json(), ensure_ascii=False, indent=2))
        except ValueError:
            print(response.text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--as", dest="who", default="guest", help="test account or guest")
    parser.add_argument("--api", help="API base URL; anything but localhost must be explicit")
    parser.add_argument("command", help="GET, POST, PUT, PATCH, DELETE, clock or ids")
    parser.add_argument("rest", nargs="*", help="path and JSON body, or the clock time")
    parser.add_argument("--reset", action="store_true", help="clock: back to the real time")
    args = parser.parse_args(argv)

    base = (args.api or os.environ.get("API_BASE_URL") or "http://localhost:8000").rstrip("/")
    if urlparse(base).hostname not in LOCAL_HOSTS and not args.api:
        raise SystemExit(f"API_BASE_URL is {base}: pass --api to call a non-local API")
    client = httpx.Client(base_url=base, timeout=60)

    if args.command == "clock":
        if args.reset:
            show(client.delete("/test/clock"))
        elif args.rest:
            show(client.put("/test/clock", json={"now": with_offset(args.rest[0])}))
        else:
            show(client.get("/test/clock"))
        return 0
    if args.command == "ids":
        for court in client.get("/courts").json():
            print(f"{court['id']}\t{court['name']}\t{court['status']}")
        return 0

    method = args.command.upper()
    if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not args.rest:
        parser.error("give a method and a path, e.g. GET /bookings/me")
    raw = args.rest[0]
    if ":/" in raw[:3] or "/Program Files/" in raw:
        parser.error(
            f"{raw!r} looks like a path that Git Bash rewrote: write it without the "
            "leading slash (bookings/me) or set MSYS_NO_PATHCONV=1"
        )
    parts = ("/" + raw.lstrip("/")).split("/")
    path = "/".join(str(uuid.uuid4()) if part == "new" else part for part in parts)
    body = json.loads(args.rest[1]) if len(args.rest) > 1 else None
    token = token_for(args.who)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    show(client.request(method, path, headers=headers, json=body))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except httpx.ConnectError as error:
        raise SystemExit(
            f"cannot reach the API or Supabase ({error}): start Docker Desktop, the Supabase "
            "stack and the API (APP_ENV=test docker compose up) first"
        ) from None
