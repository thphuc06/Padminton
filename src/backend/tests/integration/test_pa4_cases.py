"""PA4 test cases TC-01, TC-02, TC-06, TC-07 and TC-09 as specified in docs/test/test-cases.md.

The other unit and integration cases (TC-03-TC-05, TC-08, TC-10-TC-13) are checked by tests that
carry their ID in a comment or docstring; docs/test/runs-175.md maps every case to its tests.

Date D is the frozen clock's date, 08/12/2026, a day in the past, so data committed by e2e runs
or local use never overlaps these intervals. All times are in Asia/Ho_Chi_Minh; CI runs on UTC.
"""

import asyncio
import hashlib
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from app.api.deps import get_image_store
from app.core.clock import BUSINESS_TZ, FrozenClock
from app.repositories.database import get_connection
from tests.integration.conftest import court_id, create_player
from tests.integration.test_booking_api import bearer
from tests.integration.test_booking_cancellation import create_admin
from tests.unit.fakes import FakeImageStore

pytestmark = pytest.mark.db

D = datetime(2026, 12, 8, tzinfo=BUSINESS_TZ)


def at(hour: int, minute: int = 0, second: int = 0, *, day: int = 0) -> datetime:
    return D.replace(hour=hour, minute=minute, second=second) + timedelta(days=day)


def span(court: int, start: int, end: int, *, day: int = 0) -> dict[str, object]:
    return {
        "court_id": court,
        "start": at(start, day=day).isoformat(),
        "end": at(end, day=day).isoformat(),
    }


def slot(api: TestClient, court: int, hour: int, *, day: int = 0) -> dict:
    """The public schedule's slot at `hour`, read as a guest (no token)."""
    response = api.get(
        "/schedule", params={"date": at(0, day=day).date().isoformat(), "court_id": court}
    )
    assert response.status_code == 200, response.text
    slots = response.json()["courts"][0]["slots"]
    return next(s for s in slots if datetime.fromisoformat(s["start"]).hour == hour)


def post_form(court: int, start: int, end: int, *, day: int = 0, **fields: object) -> dict:
    return {
        **span(court, start, end, day=day),
        "title": "Friday doubles",
        "skill_min": 3,  # Average
        "skill_max": 5,  # Good
        "host_group_headcount": 4,
        "additional_places": 2,
        **fields,
    }


@pytest.fixture
def api(make_app, db: Connection) -> Iterator[TestClient]:
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    app.dependency_overrides[get_image_store] = FakeImageStore
    with TestClient(app) as client:
        yield client


def add_booking(
    db: Connection,
    court: int,
    owner: UUID,
    start: int,
    end: int,
    *,
    source: str = "web",
    customer: tuple[str, str] | None = None,
) -> int:
    """A Confirmed booking claim, confirmed at 09:00 on D, at VND 150,000 per slot."""
    claim = db.execute(
        text(
            "insert into public.court_claims (court_id, owner_id, kind, period, created_at)"
            " values (:court, :owner, 'booking', tstzrange(:start, :end, '[)'), :created)"
            " returning id"
        ),
        {"court": court, "owner": owner, "start": at(start), "end": at(end), "created": at(9)},
    ).scalar_one()
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at,"
            " customer_name, customer_contact)"
            " values (:id, :source, 4, :price, :confirmed, :name, :contact)"
        ),
        {
            "id": claim,
            "source": source,
            "price": 150_000 * (end - start),
            "confirmed": at(9),
            "name": customer[0] if customer else None,
            "contact": customer[1] if customer else None,
        },
    )
    return claim


def active_claims(db: Connection, court: int, start: datetime, end: datetime) -> list[tuple]:
    return db.execute(
        text(
            "select kind, owner_id from public.court_claims where court_id = :court"
            " and status = 'active' and period && tstzrange(:start, :end, '[)') order by id"
        ),
        {"court": court, "start": start, "end": end},
    ).all()


# --- TC-01: time-based rules at their exact server-time boundaries (NFR-07) --------------------

TC01_RUNS = [
    ("run-1", at(12)),
    ("run-2", at(12, 0, 1)),
    ("run-2-plus-1s", at(12, 0, 2)),
    ("run-3", at(12, 59, 59)),
    ("run-4", at(13)),
    ("run-4-plus-1s", at(13, 0, 1)),
    ("run-5", at(10, 14, 59)),
    ("run-6", at(10, 15)),
    ("run-6-plus-1s", at(10, 15, 1)),
]


@pytest.mark.parametrize(("run", "now"), TC01_RUNS, ids=[run for run, _ in TC01_RUNS])
def test_tc01_time_based_rules_switch_at_their_exact_boundaries(
    api: TestClient, db: Connection, frozen_clock: FrozenClock, run: str, now: datetime
) -> None:
    player_a = create_player(db, display_name="Player A")
    player_b = create_player(db, display_name="Player B")
    number = int(run.split("-")[1])

    if number in (1, 2):  # F1: W1 by Player A, Court 1, 18:00-19:00 on D
        court = court_id(db, "Court 1")
        w1 = add_booking(db, court, player_a, 18, 19)
        frozen_clock.set(now)
        response = api.post(f"/bookings/{w1}/cancel", headers=bearer(player_a))
        stored = db.execute(
            text(
                "select c.status, b.canceled_at, b.canceled_by from public.bookings b"
                " join public.court_claims c on c.id = b.claim_id where c.id = :id"
            ),
            {"id": w1},
        ).one()
        if number == 1:
            assert response.status_code == 200, response.text
            assert tuple(stored) == ("canceled", at(12), player_a)
            assert slot(api, court, 18)["status"] == "available"
        else:
            assert response.status_code == 409, response.text
            assert response.json()["error"]["code"] == "cancellation_deadline_passed"
            assert tuple(stored) == ("active", None, None)
            assert slot(api, court, 18)["status"] == "booked"

    elif number in (3, 4):  # F2: Player A's post P holds Court 2, 19:00-20:00; deadline 13:00
        court = court_id(db, "Court 2")
        frozen_clock.set(at(7))
        created = api.post("/posts", data=post_form(court, 19, 20), headers=bearer(player_a))
        assert created.status_code == 201, created.text
        post = created.json()["id"]
        assert datetime.fromisoformat(created.json()["hold_expires_at"]) == at(13)
        frozen_clock.set(now)
        before = slot(api, court, 19)
        started = api.put(
            f"/booking-attempts/{uuid4()}", json=span(court, 19, 20), headers=bearer(player_b)
        )
        claims = active_claims(db, court, at(19), at(20))
        hold_status = db.execute(
            text(
                "select c.status from public.court_claims c join public.recruitment_posts p"
                " on p.claim_id = c.id where p.id = :id"
            ),
            {"id": post},
        ).scalar_one()
        if number == 3:
            assert (before["status"], before["held_kind"]) == ("held", "recruitment_hold")
            assert started.status_code == 409, started.text
            assert claims == [("temporary_hold", player_a)]  # no soft lock was created
            assert hold_status == "active"
        else:
            assert before["status"] == "available"
            assert started.status_code == 200, started.text
            assert claims == [("soft_lock", player_b)]
            assert hold_status == "expired"
            details = api.get(f"/posts/{post}").json()
            assert (details["court_status"], details["recruitment_status"]) == (
                "hold_expired",
                "closed",
            )

    else:  # F3: Player A's soft lock L1, Court 3, 18:00-19:00 on D + 1, issued 10:00 on D
        court = court_id(db, "Court 3")
        operation = uuid4()
        frozen_clock.set(at(10))
        issued = api.put(
            f"/booking-attempts/{operation}",
            json=span(court, 18, 19, day=1),
            headers=bearer(player_a),
        )
        assert issued.status_code == 200, issued.text
        lock = issued.json()["lock_id"]
        assert datetime.fromisoformat(issued.json()["expires_at"]) == at(10, 15)
        frozen_clock.set(now)
        before = slot(api, court, 18, day=1)
        confirm_body = {
            "operation_id": str(operation),
            "headcount": 4,
            "accepted_total": 150_000,
        }

        def player_b_starts() -> httpx.Response:
            return api.put(
                f"/booking-attempts/{uuid4()}",
                json=span(court, 18, 19, day=1),
                headers=bearer(player_b),
            )

        def player_a_confirms() -> httpx.Response:
            return api.post(
                f"/booking-attempts/{lock}/confirm", json=confirm_body, headers=bearer(player_a)
            )

        if number == 5:
            assert (before["status"], before["held_kind"]) == ("held", "soft_lock")
            assert player_b_starts().status_code == 409
            confirmed = player_a_confirms()
            assert confirmed.status_code == 201, confirmed.text
            assert (confirmed.json()["status"], confirmed.json()["total_price"]) == (
                "confirmed",
                150_000,
            )
            claims = active_claims(db, court, at(18, day=1), at(19, day=1))
            assert claims == [("booking", player_a)]  # one booking replaces L1
        else:
            assert before["status"] == "available"
            rejected = player_a_confirms()
            assert rejected.status_code == 409, rejected.text
            assert rejected.json()["error"]["code"] == "lock_expired"
            booked = db.execute(
                text("select count(*) from public.bookings where claim_id = :id"), {"id": lock}
            ).scalar_one()
            assert booked == 0
            assert player_b_starts().status_code == 200
            claims = active_claims(db, court, at(18, day=1), at(19, day=1))
            assert claims == [("soft_lock", player_b)]


# --- TC-02: the soft-lock expiry follows the server clock only (NFR-07, BR-20) -----------------


def test_tc02_soft_lock_expiry_ignores_rereads_and_client_time(
    api: TestClient, db: Connection, frozen_clock: FrozenClock
) -> None:
    player = create_player(db)
    court = court_id(db, "Court 1")
    operation = uuid4()
    frozen_clock.set(at(10))
    first = api.put(
        f"/booking-attempts/{operation}", json=span(court, 16, 17), headers=bearer(player)
    )
    assert first.status_code == 200, first.text
    expires = first.json()["expires_at"]
    assert datetime.fromisoformat(expires) == at(10, 15)

    frozen_clock.set(at(10, 5))
    assert slot(api, court, 16)["held_kind"] == "soft_lock"
    client_time = {
        **bearer(player),
        "Date": "Tue, 08 Dec 2026 05:00:00 GMT",  # 12:00 in Asia/Ho_Chi_Minh
        "X-Client-Time": at(12).isoformat(),
    }
    again = api.put(f"/booking-attempts/{operation}", json=span(court, 16, 17), headers=client_time)
    assert again.status_code == 200, again.text
    assert again.json()["expires_at"] == expires
    stored = db.execute(
        text("select expires_at from public.court_claims where id = :id"),
        {"id": first.json()["lock_id"]},
    ).scalar_one()
    assert stored == at(10, 15)

    frozen_clock.set(at(10, 14, 59))
    assert slot(api, court, 16)["held_kind"] == "soft_lock"
    frozen_clock.set(at(10, 15))
    assert slot(api, court, 16)["status"] == "available"


# --- TC-06: the quote sums slot prices across 17:00 and 21:00 (BR-05, AC-09) ------------------


@pytest.mark.parametrize(
    ("start", "end", "prices"),
    [
        (16, 18, [120_000, 150_000]),  # into the peak period at 17:00
        (20, 22, [150_000, 120_000]),  # out of the peak period at 21:00
        (16, 22, [120_000, 150_000, 150_000, 150_000, 150_000, 120_000]),
    ],
)
@pytest.mark.parametrize("headcount", [1, 9])
def test_tc06_quote_crosses_both_peak_boundaries_and_ignores_headcount(
    api: TestClient, db: Connection, start: int, end: int, prices: list[int], headcount: int
) -> None:
    player = create_player(db)
    operation = uuid4()
    quote = api.put(
        f"/booking-attempts/{operation}",
        json=span(court_id(db, "Court 4"), start, end),
        headers=bearer(player),
    )
    assert quote.status_code == 200, quote.text
    assert quote.json()["slot_prices"] == prices
    assert quote.json()["total"] == sum(prices)
    booked = api.post(
        f"/booking-attempts/{quote.json()['lock_id']}/confirm",
        json={
            "operation_id": str(operation),
            "headcount": headcount,
            "accepted_total": sum(prices),
        },
        headers=bearer(player),
    )
    assert booked.status_code == 201, booked.text
    assert (booked.json()["headcount"], booked.json()["total_price"]) == (headcount, sum(prices))


# --- TC-07: 50 concurrent claim requests for one interval (NFR-08, BR-04) ----------------------


def _clean_up(engine: Engine, court: int, accounts: list[UUID]) -> None:
    with engine.begin() as connection:
        claims = "select id from public.court_claims where court_id = :court"
        params = {"court": court}
        for table in ("recruitment_posts", "soft_locks", "bookings"):
            column = "claim_id"
            connection.execute(
                text(f"delete from public.{table} where {column} in ({claims})"),  # noqa: S608
                params,
            )
        connection.execute(text("delete from public.court_claims where court_id = :court"), params)
        connection.execute(text("delete from public.courts where id = :court"), params)
        connection.execute(
            text("delete from public.user_profiles where id = any(:ids)"), {"ids": accounts}
        )
        connection.execute(text("delete from auth.users where id = any(:ids)"), {"ids": accounts})


@pytest.mark.parametrize("repetition", range(1, 11))
def test_tc07_exactly_one_of_fifty_mixed_claim_requests_wins(
    db_engine: Engine, make_app: Callable, repetition: int
) -> None:
    app = make_app()
    app.state.engine = db_engine
    app.dependency_overrides[get_image_store] = FakeImageStore
    with db_engine.begin() as connection:
        court = connection.execute(
            text("insert into public.courts (name) values (:name) returning id"),
            {"name": f"TC-07 {repetition} {uuid4()}"},
        ).scalar_one()
        players = [create_player(connection) for _ in range(46)]
        admins = [create_admin(connection, f"TC-07 admin {index}") for index in (1, 2)]
    interval = span(court, 18, 19, day=1)  # peak price VND 150,000; D + 1

    def booking(account: UUID):
        return ("soft_lock", account, "put", f"/booking-attempts/{uuid4()}", {"json": interval})

    def post(account: UUID):
        form = post_form(court, 18, 19, day=1, title="Concurrency test", host_group_headcount=2)
        return ("temporary_hold", account, "post", "/posts", {"data": form})

    def external(account: UUID):
        return (
            "soft_lock",
            account,
            "put",
            f"/admin/booking-attempts/{uuid4()}",
            {"json": interval},
        )

    requests = (
        [booking(p) for p in players[:40]]
        + [post(p) for p in players[40:]]
        + [external(admins[index % 2]) for index in range(4)]
    )
    assert len(requests) == 50

    async def compete() -> list[httpx.Response]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            ready = asyncio.Barrier(len(requests))

            async def send(method: str, url: str, account: UUID, body: dict) -> httpx.Response:
                await ready.wait()  # all 50 clients are prepared, then released together
                return await client.request(method, url, headers=bearer(account), **body)

            return await asyncio.gather(
                *(send(method, url, account, body) for _, account, method, url, body in requests)
            )

    try:
        responses = asyncio.run(compete())
        codes = [response.status_code for response in responses]
        assert not [code for code in codes if code >= 500], codes
        winners = [index for index, code in enumerate(codes) if 200 <= code < 300]
        assert len(winners) == 1, codes
        assert sorted(codes).count(409) == 49, codes
        kind, owner, *_ = requests[winners[0]]
        with db_engine.connect() as connection:
            claims = connection.execute(
                text(
                    "select kind, owner_id from public.court_claims where court_id = :court"
                    " and status = 'active' and period && tstzrange(:start, :end, '[)')"
                ),
                {"court": court, "start": at(18, day=1), "end": at(19, day=1)},
            ).all()
            assert claims == [(kind, owner)]
            overlaps = connection.execute(
                text(
                    "select count(*) from public.court_claims a join public.court_claims b"
                    " on a.court_id = b.court_id and a.id < b.id and a.period && b.period"
                    " where a.status = 'active' and b.status = 'active'"
                )
            ).scalar_one()
            assert overlaps == 0
            posts = connection.execute(
                text(
                    "select count(*) from public.recruitment_posts p join public.court_claims c"
                    " on c.id = p.claim_id where c.court_id = :court and p.title = :title"
                ),
                {"court": court, "title": "Concurrency test"},
            ).scalar_one()
            assert posts == (1 if kind == "temporary_hold" else 0)
            all_claims = connection.execute(
                text("select count(*) from public.court_claims where court_id = :court"),
                {"court": court},
            ).scalar_one()
            assert all_claims == 1  # no losing request left a post, hold or soft lock
    finally:
        _clean_up(db_engine, court, players + admins)


# --- TC-09: access-control matrix, role x ownership x endpoint (NFR-11, BR-01, BR-16) ----------

CALLERS = ("guest", "player_b", "player_c", "player_a", "admin_2")
OK, DENIED = "OK", "DENIED"
# Expected results per operation, in the order of CALLERS (PA4 TC-09 test data).
MATRIX: dict[int, tuple[str, str, tuple[object, ...]]] = {
    1: ("Cancel W1", "POST /bookings/{booking_id}/cancel", (401, 403, 403, OK, 403)),
    2: ("Cancel E1", "POST /bookings/{booking_id}/cancel", (401, 403, 403, 403, OK)),
    3: ("Read P's request list", "GET /posts/{post_id}/join-requests", (401, 403, 403, OK, 403)),
    4: ("Read R1", "GET /me/join-requests", (401, OK, DENIED, OK, DENIED)),
    5: ("Read R2", "GET /me/join-requests", (401, DENIED, DENIED, OK, DENIED)),
    6: (
        "Approve or reject R1",
        "POST /posts/{post_id}/join-requests/{request_id}/decision",
        (401, 403, 403, OK, 403),
    ),
    7: ("Edit P", "PATCH /posts/{post_id}", (401, 403, 403, OK, 403)),
    8: ("Convert P's hold", "POST /posts/{post_id}/booking", (401, 403, 403, OK, 403)),
    9: ("Start a direct booking", "PUT /booking-attempts/{operation_id}", (401, OK, OK, OK, 403)),
    10: ("Create a post with a hold", "POST /posts", (401, OK, OK, OK, 403)),
    11: ("Read the administrator schedule", "GET /admin/schedule", (401, 403, 403, 403, OK)),
    12: ("Read E1's booking details", "GET /admin/bookings/{booking_id}", (401, 403, 403, 403, OK)),
    13: (
        "Start an external booking",
        "PUT /admin/booking-attempts/{operation_id}",
        (401, 403, 403, 403, OK),
    ),
    14: (
        "Change the base price or a court's status",
        "PUT /admin/prices",
        (401, 403, 403, 403, OK),
    ),
    15: ("Read public schedule, board and post P", "GET /schedule", (OK, OK, OK, OK, OK)),
}
CELLS = [(row, index) for row in MATRIX for index in range(len(CALLERS))]
PRIVATE = ("Tran Van Nam", "0902222333", "0909000000", "@test.invalid")
WATCHED_TABLES = (
    "court_claims",
    "bookings",
    "soft_locks",
    "recruitment_posts",
    "join_requests",
    "price_rules",
    "venues",
    "courts",
)


def _snapshot(db: Connection) -> str:
    digest = hashlib.sha256()
    for table in WATCHED_TABLES:
        rows = db.execute(
            text(f"select t::text from public.{table} t order by t::text")  # noqa: S608
        ).scalars()
        digest.update("\n".join(rows).encode())
    return digest.hexdigest()


class World:
    """The TC-09 pre-conditions: W1, E1, post P with R1 and R2 Pending, and post P2."""

    def __init__(self, api: TestClient, db: Connection, frozen_clock: FrozenClock) -> None:
        frozen_clock.set(at(10))
        self.api = api
        self.accounts = {
            "player_a": create_player(db, display_name="Player A"),
            "player_b": create_player(db, display_name="Player B"),
            "player_c": create_player(db, display_name="Player C"),
            "player_d": create_player(db, display_name="Player D"),
            "admin_1": create_admin(db, "Admin 1"),
            "admin_2": create_admin(db, "Admin 2"),
        }
        self.court_1 = court_id(db, "Court 1")
        self.w1 = add_booking(db, self.court_1, self.accounts["player_a"], 18, 19)
        self.e1 = add_booking(
            db,
            court_id(db, "Court 3"),
            self.accounts["admin_1"],
            18,
            19,
            source="telephone",
            customer=("Tran Van Nam", "0902222333"),
        )
        self.court_2 = court_id(db, "Court 2")
        self.post = self._create_post("player_a", self.court_2, 19, 21)
        self._create_post("player_c", court_id(db, "Court 4"), 19, 20)
        self.r1 = self._join("player_b")
        self.r2 = self._join("player_d")

    def _create_post(self, host: str, court: int, start: int, end: int) -> int:
        created = self.api.post(
            "/posts", data=post_form(court, start, end), headers=self.auth(host)
        )
        assert created.status_code == 201, created.text
        return created.json()["id"]

    def _join(self, player: str) -> int:
        sent = self.api.post(
            f"/posts/{self.post}/join-requests", json={"group_size": 1}, headers=self.auth(player)
        )
        assert sent.status_code == 201, sent.text
        return sent.json()["id"]

    def auth(self, caller: str) -> dict[str, str]:
        return {} if caller == "guest" else bearer(self.accounts[caller])

    def own_requests(self, caller: str) -> httpx.Response:
        return self.api.get(
            "/me/join-requests", params={"post_id": self.post}, headers=self.auth(caller)
        )

    def host_list(self, caller: str) -> httpx.Response:
        return self.api.get(f"/posts/{self.post}/join-requests", headers=self.auth(caller))

    def read_request(self, caller: str, request: int, applicant: str) -> tuple[object, list]:
        """No endpoint reads one request: the applicant reads it in their own list (M-02) and
        the host in the post's list (M-04). Anyone else gets 403 on the post's list, and the
        request is not in their own list."""
        if caller == "guest":
            response = self.own_requests(caller)
            return response.status_code, [response]
        if caller == applicant:
            response = self.own_requests(caller)
            ids = [item["id"] for item in response.json()["requests"]]
            return (OK if response.status_code == 200 and request in ids else DENIED), [response]
        listed = self.host_list(caller)
        if listed.status_code == 200:
            ids = [item["id"] for item in listed.json()["requests"]]
            return (OK if request in ids else DENIED), [listed]
        own = self.own_requests(caller)
        visible = own.status_code == 200 and request in [r["id"] for r in own.json()["requests"]]
        return (DENIED if listed.status_code == 403 and not visible else listed.status_code), [
            listed,
            own,
        ]

    def run(self, row: int, caller: str) -> tuple[object, list]:
        api, headers = self.api, self.auth(caller)
        if row in (4, 5):
            request, applicant = (self.r1, "player_b") if row == 4 else (self.r2, "player_d")
            return self.read_request(caller, request, applicant)
        if row == 15:
            responses = [
                api.get("/schedule", params={"date": "2026-12-08"}, headers=headers),
                api.get("/posts", params={"date": "2026-12-08"}, headers=headers),
                api.get(f"/posts/{self.post}", headers=headers),
            ]
            ok = all(response.status_code == 200 for response in responses)
            return (OK if ok else [r.status_code for r in responses]), responses
        response = {
            1: lambda: api.post(f"/bookings/{self.w1}/cancel", headers=headers),
            2: lambda: api.post(f"/bookings/{self.e1}/cancel", headers=headers),
            3: lambda: self.host_list(caller),
            6: lambda: api.post(
                f"/posts/{self.post}/join-requests/{self.r1}/decision",
                json={"decision": "approve"},
                headers=headers,
            ),
            7: lambda: api.patch(
                f"/posts/{self.post}", data={"title": "Edited title"}, headers=headers
            ),
            8: lambda: api.post(
                f"/posts/{self.post}/booking",
                json={**span(self.court_2, 19, 21), "headcount": 4, "accepted_total": 300_000},
                headers=headers,
            ),
            9: lambda: api.put(
                f"/booking-attempts/{uuid4()}", json=span(self.court_1, 20, 21), headers=headers
            ),
            10: lambda: api.post("/posts", data=post_form(self.court_1, 20, 21), headers=headers),
            11: lambda: api.get("/admin/schedule", params={"date": "2026-12-08"}, headers=headers),
            12: lambda: api.get(f"/admin/bookings/{self.e1}", headers=headers),
            13: lambda: api.put(
                f"/admin/booking-attempts/{uuid4()}",
                json=span(self.court_1, 20, 21),
                headers=headers,
            ),
            14: lambda: api.put(
                "/admin/prices",
                json={
                    "base_price": 125_000,
                    "price_rules": [{"start": "17:00", "end": "21:00", "price": 150_000}],
                },
                headers=headers,
            ),
        }[row]()
        code = response.status_code
        return (code if code in (401, 403) or code >= 500 else OK), [response]


@pytest.mark.parametrize(
    ("row", "index"), CELLS, ids=[f"op{row:02d}-{CALLERS[index]}" for row, index in CELLS]
)
def test_tc09_access_control_matrix(
    api: TestClient, db: Connection, frozen_clock: FrozenClock, row: int, index: int
) -> None:
    world = World(api, db, frozen_clock)
    caller = CALLERS[index]
    expected = MATRIX[row][2][index]
    before = _snapshot(db)
    result, responses = world.run(row, caller)
    assert result == expected, [r.text for r in responses]
    if expected in (401, 403, DENIED):
        assert _snapshot(db) == before  # a rejected request changes no data
        for response in responses:
            for private in PRIVATE:
                assert private not in response.text
    if row == 15:
        for response in responses:  # BR-16: public reads carry no contact or customer data
            for private in PRIVATE:
                assert private not in response.text


def test_tc09_row_14_court_status_follows_the_price_row(
    api: TestClient, db: Connection, frozen_clock: FrozenClock
) -> None:
    """Operation 14 also covers a court's status: 401 / 403 / 403 / 403 / OK."""
    world = World(api, db, frozen_clock)
    url = f"/admin/courts/{world.court_1}"
    body = {"name": "Court 1", "status": "suspended"}
    expected = (401, 403, 403, 403, 200)
    for caller, code in zip(CALLERS, expected, strict=True):
        assert api.put(url, json=body, headers=world.auth(caller)).status_code == code


# Step 1 of PA4 TC-09: every endpoint of the OpenAPI document is public, in the matrix or listed
# below, so a protected endpoint added later fails this test until it is classified.
PUBLIC = {
    "GET /health",
    "POST /auth/register",
    "GET /venue",
    "GET /courts",
    "GET /courts/{court_id}",
    "GET /schedule",
    "GET /posts",
    "GET /posts/{post_id}",
    "GET /holds/preview",
}
# Protected endpoints that are not one of the 15 operations of the PA4 matrix: the caller's own
# data (profile, bookings, posts, requests, notifications), the later steps of an operation in
# the matrix (confirm or release a soft lock, the F09 quote), and administrator settings beyond
# prices and court status. The probe below checks that each one rejects a guest with HTTP 401.
OTHER_PROTECTED = {
    "GET /me",
    "PATCH /me/profile",
    "GET /bookings/me",
    "GET /bookings/{booking_id}",
    "GET /bookings/external",
    "GET /me/posts",
    "POST /posts/{post_id}/join-requests",
    "GET /me/notifications",
    "GET /me/notifications/hold-warnings",
    "POST /me/notifications/{notification_id}/read",
    "POST /booking-attempts/{lock_id}/confirm",
    "DELETE /booking-attempts/{operation_id}/{lock_id}",
    "GET /posts/{post_id}/booking-quote",
    "POST /admin/booking-attempts/{lock_id}/confirm",
    "DELETE /admin/booking-attempts/{operation_id}/{lock_id}",
    "GET /admin/court-settings",
    "POST /admin/courts",
    "PUT /admin/courts/{court_id}",  # operation 14, court status: see the test above
    "PUT /admin/hours",
}


def _endpoints(app_openapi: dict) -> set[str]:
    return {
        f"{method.upper()} {path}"
        for path, operations in app_openapi["paths"].items()
        for method in operations
    }


def test_tc09_every_protected_endpoint_is_in_the_matrix_and_rejects_guests(
    api: TestClient,
) -> None:
    endpoints = _endpoints(api.get("/openapi.json").json())
    in_matrix = {endpoint for _, endpoint, _ in MATRIX.values()}
    protected = endpoints - PUBLIC
    missing = protected - in_matrix - OTHER_PROTECTED
    assert not missing, f"protected endpoints without a TC-09 row: {sorted(missing)}"
    assert not (OTHER_PROTECTED | in_matrix | PUBLIC) - endpoints  # no stale entry
    for endpoint in sorted(protected):
        method, path = endpoint.split(" ", 1)
        url = path.format(
            booking_id=1,
            post_id=1,
            request_id=1,
            operation_id=uuid4(),
            lock_id=1,
            notification_id=1,
            court_id=1,
        )
        response = api.request(method, url)
        assert response.status_code == 401, f"{endpoint}: {response.status_code}"
