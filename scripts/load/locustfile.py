"""TC-67 load scenarios for Locust 2.48.0 (NFR-01, NFR-02, NFR-06; PA4 Section 4.2.14).

Scenario 1 (NFR-01), class ReadUser: 10 users, each sending one request every 2 s to the court
schedule (G-02) or the recruitment board (M-01, random filters and sorting).

Scenario 2 (NFR-02), one class per state-changing request type, 5 users each, run separately
with a data reset in between. Each user works on its own free interval or post from the
manifest of nfr01_data.py and starts one iteration every 2 s. An iteration sends the measured
request once, plus the requests that prepare it or undo it so that the next iteration finds
the same free interval (for example lock -> confirm -> cancel). Only the measured request
carries the NFR-02 name; the others are named "[setup] ...", so the P95 of each type is read
from its own name.

Every request (name, status, latency, start time) is also written to LOAD_LOG, so summary.py
can compute the P95 of the steady state and the HTTP 5xx ratio of the whole run (NFR-06).

    uvx --from locust==2.48.0 locust -f scripts/load/locustfile.py --headless \\
        --host http://localhost:8000 -u 5 -r 0.0834 -t 6m --reset-stats SoftLockUser

Environment: SUPABASE_URL, SUPABASE_ANON_KEY, TEST_PLAYER_PASSWORD, TEST_ADMIN_PASSWORD,
NFR01_MANIFEST (default: the temp folder), LOAD_LOG (optional). Tokens are never printed.
"""

import csv
import itertools
import json
import os
import random
import tempfile
import time
import uuid
from pathlib import Path

import requests
from gevent.lock import Semaphore
from locust import HttpUser, constant_pacing, events, task
from locust.exception import RescheduleTask, StopUser

MANIFEST_PATH = Path(
    os.environ.get("NFR01_MANIFEST", Path(tempfile.gettempdir()) / "padminton-nfr01-manifest.json")
)
DATA = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
DAYS = DATA["days"]
COURTS = DATA["courts"]
# Free intervals from the third day on, so every cancellation is before its deadline (BR-06).
FREE = [iv for iv in DATA["free_intervals"] if iv["start"][:10] >= DAYS[2]]
ACCOUNTS = {a["email"]: a for a in DATA["accounts"]}
PLAYERS = DATA["players"]  # load057-load200: no hold of their own (L = 2 is never reached)
PLAYERS_AVERAGE = [p for p in PLAYERS if ACCOUNTS[p]["skill"] == 3]
TOKENS: dict[str, str] = {}
TOKEN_LOCK = Semaphore()
NUMBERS = itertools.count()
RNG = random.Random(67)  # noqa: S311 - test data choices, not a secret


def token(who: str) -> str:
    """A Supabase Auth access token of a test account (cached; never printed)."""
    with TOKEN_LOCK:
        if who in TOKENS:
            return TOKENS[who]
        admin = who.startswith("admin")
        address = who if "@" in who else f"{who}@padminton.vn"
        password = os.environ["TEST_ADMIN_PASSWORD" if admin else "TEST_PLAYER_PASSWORD"]
        for attempt in range(8):
            r = requests.post(
                os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/token?grant_type=password",
                headers={"apikey": os.environ["SUPABASE_ANON_KEY"]},
                json={"email": address, "password": password},
                timeout=30,
            )
            if r.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            TOKENS[who] = r.json()["access_token"]
            return TOKENS[who]
        raise RuntimeError(f"log-in of {address} kept hitting the rate limit")


# Per-request log for summary.py (all requests, ramp-up included).
_log_file = None
_log = None


@events.init.add_listener
def _open_log(environment, **_kwargs):
    global _log_file, _log
    path = os.environ.get("LOAD_LOG")
    if path:
        _log_file = open(path, "w", newline="", encoding="utf-8")  # noqa: SIM115
        _log = csv.writer(_log_file)
        _log.writerow(["start", "name", "method", "status", "ms", "error"])


@events.request.add_listener
def _record(request_type, name, response_time, response, exception, **kwargs):
    if _log is not None:
        status = getattr(response, "status_code", 0) if response is not None else 0
        start = kwargs.get("start_time") or time.time()
        _log.writerow(
            [f"{start:.3f}", name, request_type, status, f"{response_time:.1f}", exception or ""]
        )


@events.quitting.add_listener
def _close_log(environment, **_kwargs):
    if _log_file is not None:
        _log_file.close()


class Base(HttpUser):
    abstract = True
    wait_time = constant_pacing(2)

    def call(self, who, method, path, name, expected, **kwargs):
        headers = {"Authorization": f"Bearer {token(who)}"} if who else {}
        with self.client.request(
            method, path, name=name, headers=headers, catch_response=True, **kwargs
        ) as r:
            if r.status_code != expected:
                r.failure(f"HTTP {r.status_code} {r.text[:160]}")
                raise RescheduleTask  # the next iteration starts again from a clean state
            r.success()
            return r.json() if r.content else None

    # Shared steps of the write scenarios.
    def lock(self, who, iv, name, admin=False):
        operation = str(uuid.uuid4())
        prefix = "/admin" if admin else ""
        quote = self.call(who, "PUT", f"{prefix}/booking-attempts/{operation}", name, 200, json=iv)
        return operation, quote

    def confirm(self, who, operation, quote, name):
        body = {"operation_id": operation, "headcount": 4, "accepted_total": quote["total"]}
        return self.call(
            who, "POST", f"/booking-attempts/{quote['lock_id']}/confirm", name, 201, json=body
        )

    def cancel(self, who, booking_id, name):
        return self.call(who, "POST", f"/bookings/{booking_id}/cancel", name, 200)

    def post(self, who, iv, name, places=4):
        fields = {
            "court_id": str(iv["court_id"]),
            "start": iv["start"],
            "end": iv["end"],
            "title": f"Load VU post {self.number}",
            "description": "TC-67 load run.",
            "skill_min": "1",
            "skill_max": "5",
            "host_group_headcount": "2",
            "additional_places": str(places),
        }
        return self.call(
            who, "POST", "/posts", name, 201, files={k: (None, v) for k, v in fields.items()}
        )

    def convert(self, who, post_id, name):
        quote = self.call(who, "GET", f"/posts/{post_id}/booking-quote", "[setup] hold quote", 200)
        body = {
            "court_id": quote["court_id"],
            "start": quote["start"],
            "end": quote["end"],
            "headcount": quote["min_headcount"],
            "accepted_total": quote["total"],
        }
        return self.call(who, "POST", f"/posts/{post_id}/booking", name, 201, json=body)

    def on_start(self):
        self.number = next(NUMBERS)
        self.interval = FREE[self.number * 13 % len(FREE)]
        self.player = PLAYERS[self.number % len(PLAYERS)]


class ReadUser(Base):
    """Scenario 1 (NFR-01): read-only, no account."""

    @task
    def schedule(self):
        day, court = RNG.choice(DAYS), RNG.choice(COURTS)
        self.call(
            None, "GET", f"/schedule?date={day}&court_id={court}", "GET /schedule (G-02)", 200
        )

    @task
    def board(self):
        params = {"sort": RNG.choice(["start", "skill"]), "order": RNG.choice(["asc", "desc"])}
        if RNG.random() < 0.5:
            params["date"] = RNG.choice(DAYS)
        if RNG.random() < 0.3:
            params["skill"] = RNG.randint(1, 5)
        if RNG.random() < 0.3:
            params["start_from"] = RNG.choice(["17:00", "18:00", "19:00"])
        self.call(None, "GET", "/posts", "GET /posts (M-01)", 200, params=params)


class SoftLockUser(Base):
    @task
    def iteration(self):
        operation, quote = self.lock(self.player, self.interval, "soft-lock request")
        path = f"/booking-attempts/{operation}/{quote['lock_id']}"
        self.call(self.player, "DELETE", path, "[setup] release soft lock", 204)


class ConfirmUser(Base):
    @task
    def iteration(self):
        operation, quote = self.lock(self.player, self.interval, "[setup] soft-lock request")
        booking = self.confirm(self.player, operation, quote, "booking confirmation")
        self.cancel(self.player, booking["id"], "[setup] cancellation")


class CancelUser(Base):
    @task
    def iteration(self):
        operation, quote = self.lock(self.player, self.interval, "[setup] soft-lock request")
        booking = self.confirm(self.player, operation, quote, "[setup] booking confirmation")
        self.cancel(self.player, booking["id"], "cancellation")


class PostUser(Base):
    @task
    def iteration(self):
        post = self.post(self.player, self.interval, "recruitment post with hold")
        booking = self.convert(self.player, post["id"], "[setup] hold-to-booking conversion")
        self.cancel(self.player, booking["id"], "[setup] cancellation")


class EditUser(Base):
    def on_start(self):
        super().on_start()
        self.own = self.post(self.player, self.interval, "[setup] recruitment post with hold")
        self.turn = 0

    @task
    def iteration(self):
        self.turn += 1
        text = f"TC-67 edit {self.turn}."
        path = f"/posts/{self.own['id']}"
        self.call(
            self.player,
            "PATCH",
            path,
            "recruitment post edit",
            200,
            files={"description": (None, text)},
        )


class JoinUser(Base):
    def on_start(self):
        super().on_start()
        mine = PLAYERS_AVERAGE[self.number * 3 : self.number * 3 + 3]
        pairs = [
            (player, post["id"])
            for post in DATA["posts"]
            for player in mine
            if post["skill"][0] <= 3 <= post["skill"][1] and player not in post["requesters"]
        ]
        RNG.shuffle(pairs)
        self.pairs = pairs

    @task
    def iteration(self):
        if not self.pairs:
            raise StopUser
        player, post_id = self.pairs.pop()
        path = f"/posts/{post_id}/join-requests"
        self.call(player, "POST", path, "join-request submission", 201, json={"group_size": 1})


class DecisionUser(Base):
    def on_start(self):
        super().on_start()
        second = FREE[(self.number * 13 + 1) % len(FREE)]
        self.posts = [
            self.post(self.player, iv, "[setup] recruitment post with hold", places=30)
            for iv in (self.interval, second)
        ]
        self.left = {post["id"]: 30 for post in self.posts}
        self.pairs = [(p, post["id"]) for p in PLAYERS if p != self.player for post in self.posts]
        RNG.shuffle(self.pairs)

    @task
    def iteration(self):
        if not self.pairs:
            raise StopUser
        player, post_id = self.pairs.pop()
        path = f"/posts/{post_id}/join-requests"
        request = self.call(
            player, "POST", path, "[setup] join-request submission", 201, json={"group_size": 1}
        )
        decision = "approve" if self.left[post_id] > 1 else "reject"
        if decision == "approve":
            self.left[post_id] -= 1
        path = f"/posts/{post_id}/join-requests/{request['id']}/decision"
        self.call(
            self.player, "POST", path, "join-request decision", 200, json={"decision": decision}
        )


class ExternalUser(Base):
    @task
    def iteration(self):
        admin = ("admin1", "admin2")[self.number % 2]
        operation, quote = self.lock(
            admin, self.interval, "[setup] external soft-lock request", admin=True
        )
        body = {
            "operation_id": operation,
            "accepted_total": quote["total"],
            "headcount": 4,
            "source": "telephone",
            "customer_name": f"Load customer VU {self.number}",
            "customer_contact": None,
        }
        path = f"/admin/booking-attempts/{quote['lock_id']}/confirm"
        booking = self.call(admin, "POST", path, "external booking entry", 201, json=body)
        self.cancel(admin, booking["id"], "[setup] cancellation")


class ConvertUser(Base):
    @task
    def iteration(self):
        post = self.post(self.player, self.interval, "[setup] recruitment post with hold")
        booking = self.convert(self.player, post["id"], "hold-to-booking conversion")
        self.cancel(self.player, booking["id"], "[setup] cancellation")
