"""F09 against PostgreSQL: UC-15 Confirm court booking from a recruitment post (FR-47-FR-49;
BR-15, BR-18; AC-45-AC-48; PA4 DT-3 rules R1-R8, TC-09, TC-63-TC-66, TC-86).

As in PA4 TC-63 and TC-86, the host's post holds Court 2, 19:00-21:00, created at 10:00 (deadline
13:00), with h = 4 and q = 2, and both slots cost VND 150,000 (peak). The API runs on the test's
own connection, rolled back afterwards; the server clock is frozen on a day in the past, so data
committed by e2e runs or local use can never overlap these intervals. The concurrency test
commits real rows on a court of its own and removes them afterwards.
"""

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from app.api.deps import get_image_store
from app.core.clock import BUSINESS_TZ, FrozenClock
from app.repositories.database import get_connection
from tests.conftest import TEST_JWT_SECRET
from tests.integration.conftest import court_id, create_player
from tests.unit.fakes import FakeImageStore

pytestmark = pytest.mark.db


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2025, 6, 10, hour, minute, second, tzinfo=BUSINESS_TZ)


def bearer(account_id: UUID) -> dict[str, str]:
    claims = {
        "sub": str(account_id),
        "aud": "authenticated",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, TEST_JWT_SECRET, algorithm='HS256')}"}


@pytest.fixture
def api(make_app, db: Connection, frozen_clock: FrozenClock) -> Iterator[TestClient]:
    frozen_clock.set(at(10))
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    app.dependency_overrides[get_image_store] = FakeImageStore
    yield TestClient(app)


@pytest.fixture
def host(db: Connection) -> UUID:
    return create_player(db, display_name="Lan Anh")


@pytest.fixture
def court(db: Connection) -> int:
    return court_id(db, "Court 2")


def create_post(api: TestClient, host: UUID, court: int, start: int = 19, end: int = 21) -> int:
    response = api.post(
        "/posts",
        data={
            "court_id": court,
            "start": at(start).isoformat(),
            "end": at(end).isoformat(),
            "title": "Friday doubles",
            "skill_min": 3,
            "skill_max": 5,
            "host_group_headcount": 4,
            "additional_places": 3,
        },
        headers=bearer(host),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def approve_players(api: TestClient, db: Connection, host: UUID, post: int, count: int) -> None:
    """q = count, from Approved requests of group size 1 (F08), as in PA4 TC-63."""
    for _ in range(count):
        player = create_player(db)
        sent = api.post(
            f"/posts/{post}/join-requests", json={"group_size": 1}, headers=bearer(player)
        )
        assert sent.status_code == 201, sent.text
        decided = api.post(
            f"/posts/{post}/join-requests/{sent.json()['id']}/decision",
            json={"decision": "approve"},
            headers=bearer(host),
        )
        assert decided.json()["status"] == "approved", decided.text


@pytest.fixture
def post(api: TestClient, db: Connection, host: UUID, court: int) -> int:
    """PA4 TC-63/TC-86: Court 2, 19:00-21:00, deadline 13:00, h = 4, q = 2 (p = 6)."""
    post = create_post(api, host, court)
    approve_players(api, db, host, post, 2)
    return post


def confirm(
    api: TestClient,
    actor: UUID,
    post: int,
    court: int,
    *,
    start: int = 19,
    end: int = 21,
    headcount: int = 6,
    total: int = 300_000,
):
    return api.post(
        f"/posts/{post}/booking",
        json={
            "court_id": court,
            "start": at(start).isoformat(),
            "end": at(end).isoformat(),
            "headcount": headcount,
            "accepted_total": total,
        },
        headers=bearer(actor),
    )


def claim_of(db: Connection, post: int) -> tuple[str, str, datetime | None]:
    row = db.execute(
        text(
            "select c.kind, c.status, c.expires_at from public.recruitment_posts p"
            " join public.court_claims c on c.id = p.claim_id where p.id = :id"
        ),
        {"id": post},
    ).one()
    return (row.kind, row.status, row.expires_at)


def bookings_and_soft_locks(db: Connection, post: int) -> tuple[int, int]:
    claim = db.execute(
        text("select claim_id from public.recruitment_posts where id = :id"), {"id": post}
    ).scalar_one()
    return (
        db.execute(
            text("select count(*) from public.bookings where claim_id = :id"), {"id": claim}
        ).scalar_one(),
        db.execute(
            text(
                "select count(*) from public.soft_locks s join public.court_claims c"
                " on c.id = s.claim_id where c.court_id = (select court_id from"
                " public.court_claims where id = :id)"
            ),
            {"id": claim},
        ).scalar_one(),
    )


def error_fields(response: httpx.Response) -> list[tuple[str, str]]:
    error = response.json()["error"]
    return [(f["field"], f["code"]) for f in error["fields"]] or [("", error["code"])]


def assert_hold_unchanged(db: Connection, post: int) -> None:
    # FR-49: no booking and no soft lock; the valid hold keeps its deadline.
    assert claim_of(db, post) == ("temporary_hold", "active", at(13))
    assert bookings_and_soft_locks(db, post) == (0, 0)


# --- UC-15 main flow -----------------------------------------------------------------------


def test_tc86_the_host_converts_the_exact_hold_with_p_equal_to_h_plus_q(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    # TC-86, AC-45a, DT-3 R1. Step 2: p is prefilled as h + q = 6 and the quote is VND 300,000.
    quote = api.get(f"/posts/{post}/booking-quote", headers=bearer(host))
    assert quote.status_code == 200, quote.text
    body = quote.json()
    assert (body["court_id"], body["court_name"], body["min_headcount"], body["total"]) == (
        court,
        "Court 2",
        6,
        300_000,
    )
    assert (body["slot_prices"], body["peak_slots"]) == ([150_000, 150_000], [True, True])
    assert body["start"] == "2025-06-10T19:00:00+07:00"
    assert body["hold_expires_at"] == "2025-06-10T13:00:00+07:00"
    assert body["cancellation_deadline"] == "2025-06-10T13:00:00+07:00"
    holds_before = db.execute(
        text(
            "select count(*) from public.court_claims where owner_id = :id"
            " and kind = 'temporary_hold' and status = 'active'"
        ),
        {"id": host},
    ).scalar_one()

    response = confirm(api, host, post, court)

    assert response.status_code == 201, response.text
    booking = response.json()
    assert (booking["status"], booking["headcount"], booking["total_price"]) == (
        "confirmed",
        6,
        300_000,
    )
    assert (booking["court_id"], booking["from_recruitment"]) == (court, True)
    # Step 3-4: the hold row became the booking (no soft lock); the post is Court Secured.
    assert claim_of(db, post) == ("booking", "active", None)
    assert bookings_and_soft_locks(db, post) == (1, 0)
    view = api.get(f"/posts/{post}").json()
    assert (view["court_status"], view["hold_expires_at"]) == ("court_secured", None)
    slots = api.get("/schedule", params={"date": "2025-06-10", "court_id": court}).json()
    labels = {s["start"][11:16]: s["status"] for s in slots["courts"][0]["slots"]}
    assert (labels["19:00"], labels["20:00"]) == ("booked", "booked")
    # Post-condition: the host's valid-hold count decreases by 1 (BR-09).
    holds_after = db.execute(
        text(
            "select count(*) from public.court_claims where owner_id = :id"
            " and kind = 'temporary_hold' and status = 'active'"
        ),
        {"id": host},
    ).scalar_one()
    assert holds_after == holds_before - 1
    # The booking is in the host's own bookings (P-04).
    mine = api.get("/bookings/me", headers=bearer(host)).json()["bookings"]
    assert [b["id"] for b in mine] == [booking["id"]]


def test_a_larger_headcount_is_accepted(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    response = confirm(api, host, post, court, headcount=9)
    assert response.status_code == 201
    assert response.json()["headcount"] == 9


# --- Rejections that change nothing (FR-49) --------------------------------------------------


def test_tc63_r3_another_player_cannot_convert_the_hold(
    api: TestClient, db: Connection, court: int, post: int
) -> None:
    # TC-63 run 1, AC-45b: Player B is not the host.
    other = create_player(db, display_name="Minh Khoa")
    response = confirm(api, other, post, court)
    assert response.status_code == 403
    assert api.get(f"/posts/{post}/booking-quote", headers=bearer(other)).status_code == 403
    assert_hold_unchanged(db, post)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"end": 20, "total": 150_000}, "start"),  # TC-63 run 2: only 19:00-20:00
        ({"start": 20, "total": 150_000}, "start"),
        ({"start": 18, "end": 21, "total": 450_000}, "start"),  # larger than the hold
    ],
)
def test_tc63_r6_a_partial_or_different_interval_is_rejected(
    api: TestClient, db: Connection, host: UUID, court: int, post: int, change: dict, field: str
) -> None:
    # AC-45c: the request must match the exact court and the entire interval of the hold.
    response = confirm(api, host, post, court, **change)
    assert response.status_code == 422
    assert error_fields(response) == [(field, "not_hold_interval")]
    assert_hold_unchanged(db, post)


def test_tc63_r6_another_court_is_rejected(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    response = confirm(api, host, post, court_id(db, "Court 3"))
    assert response.status_code == 422
    assert error_fields(response) == [("court_id", "not_hold_interval")]
    assert_hold_unchanged(db, post)


@pytest.mark.parametrize(("headcount", "code"), [(5, "below_planned"), (32_768, "out_of_range")])
def test_tc63_r7_an_invalid_headcount_is_rejected(
    api: TestClient, db: Connection, host: UUID, court: int, post: int, headcount: int, code: str
) -> None:
    # TC-63 run 3, AC-45d, BR-18: p must be at least h + q = 6 (and fit a smallint).
    response = confirm(api, host, post, court, headcount=headcount)
    assert response.status_code == 422
    assert error_fields(response) == [("headcount", code)]
    assert_hold_unchanged(db, post)


@pytest.mark.parametrize(
    ("now", "status"),
    [(at(12, 59, 59), 201), (at(13), 409)],
)
def test_tc64_r5_the_hold_deadline_is_exact(
    api: TestClient,
    db: Connection,
    host: UUID,
    court: int,
    post: int,
    frozen_clock: FrozenClock,
    now: datetime,
    status: int,
) -> None:
    # TC-64, AC-47, BR-08: at 13:00:00 the hold no longer counts and nothing is converted.
    frozen_clock.set(now)
    response = confirm(api, host, post, court)
    assert response.status_code == status, response.text
    if status == 409:
        assert error_fields(response) == [("", "hold_expired")]
        assert bookings_and_soft_locks(db, post) == (0, 0)
        assert api.get(f"/posts/{post}").json()["court_status"] == "hold_expired"
        quote = api.get(f"/posts/{post}/booking-quote", headers=bearer(host))
        assert (quote.status_code, error_fields(quote)) == (409, [("", "hold_expired")])


def test_tc64_r8_a_changed_price_shows_the_new_quote_and_can_be_accepted_again(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    # TC-64, AC-48: the 19:00 slot price changes after the host viewed the quote.
    db.execute(text("update public.price_rules set price = 160000"))
    stale = confirm(api, host, post, court, total=300_000)
    assert stale.status_code == 409
    error = stale.json()["error"]
    assert error["code"] == "price_changed"
    assert error["quote"]["total"] == 320_000
    assert_hold_unchanged(db, post)

    accepted = confirm(api, host, post, court, total=error["quote"]["total"])
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["total_price"] == 320_000


def test_tc65_r2_a_court_suspended_after_the_hold_was_created_does_not_block(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    # TC-65, AC-45e, BR-14/BR-15: the protected conversion is still allowed.
    db.execute(text("update public.courts set status = 'suspended' where id = :id"), {"id": court})
    response = confirm(api, host, post, court)
    assert response.status_code == 201, response.text
    assert claim_of(db, post) == ("booking", "active", None)
    assert bookings_and_soft_locks(db, post) == (1, 0)


# --- Repeated submissions (AC-46, DT-3 R4) ------------------------------------------------------


def test_tc66_r4_a_repeated_conversion_returns_the_existing_booking(
    api: TestClient, db: Connection, host: UUID, court: int, post: int, frozen_clock: FrozenClock
) -> None:
    first = confirm(api, host, post, court)
    assert first.status_code == 201
    again = confirm(api, host, post, court)
    assert again.status_code == 200
    assert again.json() == first.json()
    # Even after the former deadline (PA3 Section 4.6) and with other input.
    frozen_clock.set(at(14))
    later = confirm(api, host, post, court, headcount=99, total=1)
    assert (later.status_code, later.json()["id"]) == (200, first.json()["id"])
    assert bookings_and_soft_locks(db, post) == (1, 0)
    quote = api.get(f"/posts/{post}/booking-quote", headers=bearer(host))
    assert (quote.status_code, error_fields(quote)) == (409, [("", "hold_converted")])


def test_a_canceled_linked_booking_is_returned_with_its_status(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    booking = confirm(api, host, post, court).json()
    canceled = api.post(f"/bookings/{booking['id']}/cancel", headers=bearer(host))
    assert canceled.json()["status"] == "canceled"
    again = confirm(api, host, post, court)
    assert (again.status_code, again.json()["status"]) == (200, "canceled")
    assert api.get(f"/posts/{post}").json()["court_status"] == "court_canceled"


# --- Access (NFR-11, PA4 TC-09 row 8: 401 / 403 / 403 / OK / 403) ------------------------------


def test_tc09_only_the_host_converts(
    api: TestClient, db: Connection, court: int, post: int
) -> None:
    admin = create_player(db, display_name="Admin")
    db.execute(text("update public.user_profiles set role = 'admin' where id = :id"), {"id": admin})
    body = {
        "court_id": court,
        "start": at(19).isoformat(),
        "end": at(21).isoformat(),
        "headcount": 6,
        "accepted_total": 300_000,
    }
    assert api.post(f"/posts/{post}/booking", json=body).status_code == 401
    assert api.get(f"/posts/{post}/booking-quote").status_code == 401
    assert api.post(f"/posts/{post}/booking", json=body, headers=bearer(admin)).status_code == 403
    assert api.get(f"/posts/{post}/booking-quote", headers=bearer(admin)).status_code == 403
    assert confirm(api, create_player(db), 999_999_999, court).status_code == 404
    assert_hold_unchanged(db, post)


@pytest.mark.parametrize(
    "change",
    [
        {"headcount": "6"},  # strings are not numbers
        {"accepted_total": 0},
        {"start": "2025-06-10T19:00:00"},  # an instant needs its offset
        {"role": "admin"},
    ],
)
def test_malformed_requests_are_rejected(
    api: TestClient, db: Connection, host: UUID, court: int, post: int, change: dict
) -> None:
    body = {
        "court_id": court,
        "start": at(19).isoformat(),
        "end": at(21).isoformat(),
        "headcount": 6,
        "accepted_total": 300_000,
        **change,
    }
    response = api.post(f"/posts/{post}/booking", json=body, headers=bearer(host))
    assert response.status_code == 422
    assert_hold_unchanged(db, post)


# --- BR-18 after the conversion (F08 and F06 keep p >= h + q) ------------------------------


def test_br18_a_later_approval_raises_the_linked_booking_headcount(
    api: TestClient, db: Connection, host: UUID, court: int, post: int
) -> None:
    booking = confirm(api, host, post, court).json()
    approve_players(api, db, host, post, 1)  # q = 3, so h + q = 7 > p = 6
    headcount = db.execute(
        text("select headcount from public.bookings where claim_id = :id"), {"id": booking["id"]}
    ).scalar_one()
    assert headcount == 7


# --- NFR-08, AC-46: a double click sends two requests at once -----------------------------------


def test_ac46_two_concurrent_conversions_create_one_booking(db_engine: Engine, make_app) -> None:
    app = make_app()
    app.state.engine = db_engine
    start = datetime(2026, 12, 8, 19, tzinfo=BUSINESS_TZ)  # the frozen clock is 10:00 that day
    with db_engine.begin() as db:
        court = db.execute(
            text("insert into public.courts (name) values (:name) returning id"),
            {"name": f"F09 race {uuid4()}"},
        ).scalar_one()
        host = create_player(db, display_name="Race host")
        claim = db.execute(
            text(
                "insert into public.court_claims"
                " (court_id, owner_id, period, kind, status, expires_at, created_at)"
                " values (:court, :owner, tstzrange(:start, :end, '[)'), 'temporary_hold',"
                " 'active', :expires, :created) returning id"
            ),
            {
                "court": court,
                "owner": host,
                "start": start,
                "end": start + timedelta(hours=2),
                "expires": start.replace(hour=13),
                "created": start.replace(hour=9),
            },
        ).scalar_one()
        post = db.execute(
            text(
                "insert into public.recruitment_posts (claim_id, title, skill_min, skill_max,"
                " host_group_headcount, additional_places) values (:claim, 'Race', 3, 5, 4, 2)"
                " returning id"
            ),
            {"claim": claim},
        ).scalar_one()
    body = {
        "court_id": court,
        "start": start.isoformat(),
        "end": (start + timedelta(hours=2)).isoformat(),
        "headcount": 4,
        "accepted_total": 300_000,
    }

    async def double_click():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return await asyncio.gather(
                *(
                    client.post(f"/posts/{post}/booking", json=body, headers=bearer(host))
                    for _ in range(2)
                )
            )

    try:
        responses = asyncio.run(double_click())
        assert sorted(r.status_code for r in responses) == [200, 201]
        assert responses[0].json()["id"] == responses[1].json()["id"] == claim
        with db_engine.connect() as db:
            assert (
                db.execute(
                    text("select count(*) from public.bookings where claim_id = :id"), {"id": claim}
                ).scalar_one()
                == 1
            )
    finally:
        with db_engine.begin() as db:
            db.execute(text("delete from public.bookings where claim_id = :id"), {"id": claim})
            db.execute(text("delete from public.recruitment_posts where id = :id"), {"id": post})
            db.execute(text("delete from public.court_claims where id = :id"), {"id": claim})
            db.execute(text("delete from public.courts where id = :id"), {"id": court})
            db.execute(text("delete from public.user_profiles where id = :id"), {"id": host})
            db.execute(text("delete from auth.users where id = :id"), {"id": host})
