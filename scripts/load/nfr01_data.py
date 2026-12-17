"""Seed and check the NFR-01 load data set of TC-67 through the API (PA4 Table 2.5d).

The data set: 6 courts over the next 14 days, 200 accounts, 504 bookings, 112 recruitment posts
with holds, 336 join requests and 200 notifications, plus free intervals for the virtual users.
Everything is created through the public API, as a user would, so the same script serves the
local stack and (only with explicit approval, PA4 TR8) production:

  * Courts 5 and 6 are added by Admin 1.
  * load001 ... load200@test.invalid register through POST /auth/register (fictional data;
    the purge workflow deletes every @test.invalid account with its data).
  * 6 bookings per court and day (06:00, 08:00, ..., 16:00): 200 web bookings by players and
    304 external bookings by the administrators. A web booking records one notification
    (F10 trigger), an external one does not, so the data set has exactly 200 notifications.
  * 8 posts per day (Courts 1-4 at 18:00 and 20:00) by load001-load056, two each (L = 2), with
    h = 2, a = 4 and a skill range from [Weak, Average] to [Weak, Good].
  * 3 Pending join requests per post by load057-load200 (group of 1, skill inside the range).
  * Every other hour (05:00, 07:00, ..., 21:00 and the evening of Courts 5 and 6) stays free.

The manifest (accounts, posts, free intervals; no passwords or tokens) is written to
--manifest for the Locust file. Run from src/backend:

    uv run --env-file ../../.env python ../../scripts/load/nfr01_data.py seed
    uv run --env-file ../../.env python ../../scripts/load/nfr01_data.py report

For production (Scenario 1 of TC-67, only with the team's approval, PA4 TR8):

  * --web-only makes all 504 bookings web bookings of the load accounts, so the purge workflow
    (purge-test-registrations, which removes what @test.invalid accounts own) deletes every
    booking. External bookings belong to the administrators and would stay behind. The data
    set then has 504 notifications instead of 200; Scenario 1 does not read notifications.
  * --courts 4 keeps the four existing courts (9 bookings per court and day: 05:00, 06:00,
    08:00, 09:00, 11:00, 12:00, 14:00, 15:00, 16:00), so no court has to be added; --courts 6
    adds Courts 5 and 6, which `suspend-extra-courts` suspends afterwards (courts cannot be
    deleted).
  * A non-local API needs --api and --allow-remote; `seed` stops if load001@test.invalid
    already exists (purge first). `report` counts what the administrator schedule shows, to
    compare the data before and after a session.

    ... nfr01_data.py report --api <API>
    ... nfr01_data.py seed --api <API> --allow-remote --web-only --courts 4
    (Locust ReadUser, then the purge workflow)
    ... nfr01_data.py suspend-extra-courts --api <API> --allow-remote     # only with --courts 6
    ... nfr01_data.py report --api <API>

Accounts use TEST_PLAYER_PASSWORD; administrators TEST_ADMIN_PASSWORD. Passwords and tokens
are never printed. Only a local API is called unless --api is given explicitly.
"""

import argparse
import json
import os
import random
import sys
import tempfile
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import httpx

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
DAYS = 14
ACCOUNTS = 200
HOSTS = 56  # load001-load056 host two posts each (L = 2)
BOOKING_HOURS = {6: (6, 8, 10, 12, 14, 16), 4: (5, 6, 8, 9, 11, 12, 14, 15, 16)}
EXTRA_COURTS = ("Court 5", "Court 6")
POST_HOURS = (18, 20)
POST_COURTS = 4
WEB_BOOKINGS = 200
REQUESTS_PER_POST = 3
RANGES = ((1, 3), (2, 4), (3, 5), (1, 5))
DEFAULT_MANIFEST = Path(tempfile.gettempdir()) / "padminton-nfr01-manifest.json"
RATE_LIMIT_WAIT = 20 * 60  # seconds


def env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"{name} is not set: run with --env-file ../../.env from src/backend")
    return value


def email(i: int) -> str:
    return f"load{i:03d}@test.invalid"


def skill(i: int) -> int:
    return i % 5 + 1


class Api:
    """The API and Supabase Auth, with one cached token per account (never printed)."""

    def __init__(self, base: str) -> None:
        self.client = httpx.Client(base_url=base, timeout=60)
        self.auth = env("SUPABASE_URL").rstrip("/") + "/auth/v1/token?grant_type=password"
        self.tokens: dict[str, str] = {}
        self.lock = threading.Lock()
        self.calls: Counter[str] = Counter()

    def token(self, who: str) -> str:
        with self.lock:
            if who in self.tokens:
                return self.tokens[who]
        password = env("TEST_ADMIN_PASSWORD" if who.startswith("admin") else "TEST_PLAYER_PASSWORD")
        address = who if "@" in who else f"{who}@padminton.vn"
        # Supabase Auth limits password log-ins per IP address (HTTP 429). Production may
        # throttle the 200 log-ins of a seed: wait and retry, for up to RATE_LIMIT_WAIT.
        deadline = time.monotonic() + RATE_LIMIT_WAIT
        attempt = 0
        while True:
            r = httpx.post(
                self.auth,
                headers={"apikey": env("SUPABASE_ANON_KEY")},
                json={"email": address, "password": password},
                timeout=30,
            )
            if r.status_code == 429 and time.monotonic() < deadline:
                attempt += 1
                if attempt == 1 or attempt % 5 == 0:
                    print(f"Supabase Auth rate limit (HTTP 429) for {address}: waiting", flush=True)
                time.sleep(min(60, 5 * attempt))
                continue
            if r.status_code != 200:
                raise SystemExit(f"log-in of {address} failed: HTTP {r.status_code}")
            with self.lock:
                self.tokens[who] = r.json()["access_token"]
                return self.tokens[who]

    def call(self, who: str | None, method: str, path: str, **kwargs: object) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.token(who)}"} if who else {}
        r = self.client.request(method, path, headers=headers, **kwargs)  # type: ignore[arg-type]
        with self.lock:
            self.calls[f"{r.status_code // 100}xx"] += 1
        return r

    def ok(self, who: str | None, method: str, path: str, expected: int, **kwargs: object) -> dict:
        r = self.call(who, method, path, **kwargs)
        if r.status_code != expected:
            raise SystemExit(f"{method} {path} as {who}: HTTP {r.status_code} {r.text[:300]}")
        return r.json() if r.content else {}


def iso(day: date, hour: int) -> str:
    return f"{day.isoformat()}T{hour:02d}:00:00+07:00"


def interval(court: int, day: date, hour: int) -> dict:
    return {"court_id": court, "start": iso(day, hour), "end": iso(day, hour + 1)}


def server_today(api: Api) -> date:
    return date.fromisoformat(api.ok(None, "GET", "/schedule?court_id=1", 200)["date"])


def ensure_courts(api: Api, count: int) -> list[dict]:
    settings = api.ok("admin1", "GET", "/admin/court-settings", 200)
    names = {court["name"] for court in settings["courts"]}
    for name in EXTRA_COURTS if count == 6 else ():
        if name not in names:
            api.ok(
                "admin1",
                "POST",
                "/admin/courts",
                201,
                json={"name": name, "description": "TC-67 load court"},
            )
    courts = api.ok(None, "GET", "/courts", 200)
    active = [c for c in courts if c["status"] == "active"]
    if len(active) < count:
        raise SystemExit(f"{count} active courts are needed, found {len(active)}")
    return sorted(active, key=lambda c: c["id"])[:count]


def already_seeded(api: Api) -> bool:
    """True when load001@test.invalid can log in, i.e. a data set was seeded and not purged."""
    r = httpx.post(
        api.auth,
        headers={"apikey": env("SUPABASE_ANON_KEY")},
        json={"email": email(1), "password": env("TEST_PLAYER_PASSWORD")},
        timeout=30,
    )
    return r.status_code == 200


def suspend_extra_courts(api: Api) -> None:
    settings = api.ok("admin1", "GET", "/admin/court-settings", 200)
    for court in settings["courts"]:
        if court["name"] in EXTRA_COURTS and court["status"] == "active":
            body = {
                "name": court["name"],
                "description": court["description"],
                "status": "suspended",
            }
            api.ok("admin1", "PUT", f"/admin/courts/{court['id']}", 200, json=body)
            print(f"{court['name']} suspended")
        elif court["name"] in EXTRA_COURTS:
            print(f"{court['name']} already {court['status']}")


def register(api: Api, i: int) -> dict:
    body = {
        "email": email(i),
        "password": env("TEST_PLAYER_PASSWORD"),
        "display_name": f"Load Player {i:03d}",
        "phone": f"0908{i:06d}",
        "skill_level": skill(i),
    }
    r = api.call(None, "POST", "/auth/register", json=body)
    taken = r.status_code == 422 and "email_taken" in r.text
    if r.status_code != 201 and not taken:
        raise SystemExit(f"registration of {email(i)}: HTTP {r.status_code} {r.text[:200]}")
    me = api.ok(email(i), "GET", "/me", 200)
    return {"i": i, "email": email(i), "id": me["id"], "skill": me["skill_level"], "new": not taken}


def book(api: Api, job: dict) -> str:
    operation = str(uuid.uuid4())
    if job["web"]:
        quote = api.ok(
            job["who"], "PUT", f"/booking-attempts/{operation}", 200, json=job["interval"]
        )
        api.ok(
            job["who"],
            "POST",
            f"/booking-attempts/{quote['lock_id']}/confirm",
            201,
            json={"operation_id": operation, "headcount": 4, "accepted_total": quote["total"]},
        )
        return "web"
    quote = api.ok(
        job["who"], "PUT", f"/admin/booking-attempts/{operation}", 200, json=job["interval"]
    )
    api.ok(
        job["who"],
        "POST",
        f"/admin/booking-attempts/{quote['lock_id']}/confirm",
        201,
        json={
            "operation_id": operation,
            "accepted_total": quote["total"],
            "headcount": 4,
            "source": ("telephone", "counter", "other")[job["n"] % 3],
            "customer_name": f"Load customer {job['n']:03d}",
            "customer_contact": None,
        },
    )
    return "external"


def join(api: Api, post_id: int, player: str) -> dict:
    return api.ok(player, "POST", f"/posts/{post_id}/join-requests", 201, json={"group_size": 1})


def create_post(
    api: Api, host: str, court: int, day: date, hour: int, n: int, low: int, high: int
) -> dict:
    fields = {
        **{k: str(v) for k, v in interval(court, day, hour).items()},
        "title": f"Load post {n:03d}",
        "description": "TC-67 load data (NFR-01).",
        "skill_min": str(low),
        "skill_max": str(high),
        "host_group_headcount": "2",
        "additional_places": "4",
    }
    post = api.ok(host, "POST", "/posts", 201, files={k: (None, v) for k, v in fields.items()})
    keep = {"id": post["id"], "host": host, "court": court, "skill": [low, high]}
    return keep | {"start": post["start"], "end": post["end"]}


def seed(api: Api, manifest: Path, parallel: int, court_count: int, web_only: bool) -> None:
    started = time.monotonic()
    if already_seeded(api):
        raise SystemExit(f"{email(1)} already exists: run the purge before seeding again")
    today = server_today(api)
    days = [today + timedelta(days=d) for d in range(1, DAYS + 1)]
    courts = [c["id"] for c in ensure_courts(api, court_count)]
    hours = BOOKING_HOURS[court_count]
    print(
        f"server date {today}; days {days[0]} .. {days[-1]}; courts {courts}; web only {web_only}"
    )

    with ThreadPoolExecutor(parallel) as pool:
        accounts = list(pool.map(lambda i: register(api, i), range(1, ACCOUNTS + 1)))
    new = sum(a["new"] for a in accounts)
    print(f"accounts: {new} registered, {len(accounts) - new} existed")
    players = [a for a in accounts if a["i"] > HOSTS]

    slots = [(court, day, hour) for day in days for court in courts for hour in hours]
    order = list(range(len(slots)))
    random.Random(67).shuffle(order)  # noqa: S311 - a fixed order, not a secret
    web = set(order if web_only else order[:WEB_BOOKINGS])
    jobs = [
        {
            "n": n,
            "web": n in web,
            "interval": interval(*slot),
            "who": players[n % len(players)]["email"] if n in web else ("admin1", "admin2")[n % 2],
        }
        for n, slot in enumerate(slots)
    ]
    with ThreadPoolExecutor(parallel) as pool:
        kinds = Counter(pool.map(lambda job: book(api, job), jobs))
    print(f"bookings: {dict(kinds)}")

    post_slots = [
        (court, day, hour) for day in days for court in courts[:POST_COURTS] for hour in POST_HOURS
    ]
    hosts = [a["email"] for a in accounts if a["i"] <= HOSTS]
    work = [
        (hosts[n // 2], court, day, hour, n + 1, *RANGES[n % len(RANGES)])
        for n, (court, day, hour) in enumerate(post_slots)
    ]
    with ThreadPoolExecutor(parallel) as pool:
        posts = list(pool.map(lambda w: create_post(api, *w), work))
    print(f"posts with holds: {len(posts)}")

    pointer = 0
    pairs = []
    for post in posts:
        low, high = post["skill"]
        chosen: list[dict] = []
        while len(chosen) < REQUESTS_PER_POST:
            player = players[pointer % len(players)]
            pointer += 1
            if low <= player["skill"] <= high and player not in chosen:
                chosen.append(player)
        pairs += [(post["id"], p["email"]) for p in chosen]
        post["requesters"] = [p["email"] for p in chosen]
    with ThreadPoolExecutor(parallel) as pool:
        list(pool.map(lambda pair: join(api, *pair), pairs))
    print(f"join requests: {len(pairs)} Pending")

    busy = {(c, d, h) for c, d, h in slots} | {(c, d, h) for c, d, h in post_slots}
    free = [
        interval(court, day, hour)
        for day in days
        for court in courts
        for hour in range(5, 22)
        if (court, day, hour) not in busy
    ]
    data = {
        "api": str(api.client.base_url),
        "server_date": today.isoformat(),
        "days": [d.isoformat() for d in days],
        "courts": courts,
        "web_only": web_only,
        "accounts": [{k: a[k] for k in ("i", "email", "id", "skill")} for a in accounts],
        "hosts": hosts,
        "players": [p["email"] for p in players],
        "posts": posts,
        "free_intervals": free,
    }
    manifest.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"free intervals: {len(free)}; manifest {manifest}")
    print(f"API calls: {dict(api.calls)}; {time.monotonic() - started:.0f} s")


def report(api: Api, manifest: Path) -> None:
    """What a user can see through the API: courts, booked and held slots, open posts."""
    data = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else None
    today = server_today(api)
    days = [today + timedelta(days=d) for d in range(1, DAYS + 1)]
    courts = api.ok(None, "GET", "/courts", 200)
    labels: Counter[str] = Counter()
    for day in days:
        schedule = api.ok(None, "GET", f"/schedule?date={day.isoformat()}", 200)
        for court in schedule["courts"]:
            for s in court["slots"]:
                labels[s["status"] + ("/" + s["held_kind"] if s.get("held_kind") else "")] += 1
    board = api.ok(None, "GET", "/posts", 200)
    board_posts = board if isinstance(board, list) else board.get("posts", board.get("items", []))
    entries: Counter[str] = Counter()
    load = 0
    for day in days:
        schedule = api.ok("admin1", "GET", f"/admin/schedule?date={day.isoformat()}", 200)
        for e in schedule["entries"]:
            entries[f"{e['kind']}/{e.get('source') or '-'}/{e['status']}"] += 1
            names = (e.get("owner_name") or "", e.get("customer_name") or "")
            load += any(n.startswith(("Load Player", "Load customer")) for n in names)
    print(f"courts: {len(courts)} ({', '.join(c['name'] + ' ' + c['status'] for c in courts)})")
    print(f"slots over {days[0]} .. {days[-1]}: {dict(labels)}")
    print(f"administrator schedule entries: {dict(entries)}; of load accounts or customers: {load}")
    print(f"open posts on the board: {len(board_posts)}")
    if data:
        sizes = {key: len(data[key]) for key in ("accounts", "posts", "free_intervals")}
        print(f"manifest: {sizes}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=["seed", "report", "suspend-extra-courts"])
    parser.add_argument("--api", help="API base URL; anything but localhost must be explicit")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--parallel", type=int, default=4, help="concurrent calls")
    parser.add_argument("--courts", type=int, choices=[4, 6], default=6, help="courts to use")
    parser.add_argument("--web-only", action="store_true", help="all bookings are web bookings")
    parser.add_argument("--allow-remote", action="store_true", help="allow writes to a remote API")
    args = parser.parse_args(argv)
    base = (args.api or os.environ.get("API_BASE_URL") or "http://localhost:8000").rstrip("/")
    local = urlparse(base).hostname in LOCAL_HOSTS
    if not local and not args.api:
        raise SystemExit(f"API_BASE_URL is {base}: pass --api to call a non-local API")
    if not local and args.command != "report" and not args.allow_remote:
        raise SystemExit(f"{args.command} writes to {base}: pass --allow-remote (PA4 TR8)")
    api = Api(base)
    if args.command == "seed":
        seed(api, args.manifest, args.parallel, args.courts, args.web_only)
    elif args.command == "suspend-extra-courts":
        suspend_extra_courts(api)
    else:
        report(api, args.manifest)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except httpx.ConnectError as error:
        raise SystemExit(f"cannot reach the API or Supabase ({error})") from None
