"""F03 AC-09 to AC-14 and NFR-08 against PostgreSQL."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.database import get_connection
from tests.conftest import TEST_JWT_SECRET
from tests.integration.conftest import court_id, create_player
from tests.integration.test_courts_api import add_booking, add_claim, at, slots_by_hour

pytestmark = pytest.mark.db


def bearer(account_id: UUID) -> dict[str, str]:
    token = jwt.encode(
        {
            "sub": str(account_id),
            "aud": "authenticated",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def interval(court: int, start: int, end: int) -> dict:
    return {"court_id": court, "start": at(start).isoformat(), "end": at(end).isoformat()}


class BookingApi:
    def __init__(self, client, court, owner):
        self.client = client
        self.court = court
        self.owner = owner
        self.operation = uuid4()

    def start(self, start=16, end=18):
        return self.client.put(
            f"/booking-attempts/{self.operation}",
            json=interval(self.court, start, end),
            headers=bearer(self.owner),
        )

    def confirm(self, lock, *, headcount=4, total=270000, actor=None, operation=None):
        return self.client.post(
            f"/booking-attempts/{lock}/confirm",
            json={
                "operation_id": str(operation or self.operation),
                "headcount": headcount,
                "accepted_total": total,
            },
            headers=bearer(actor or self.owner),
        )

    def release(self, lock, actor=None):
        return self.client.delete(
            f"/booking-attempts/{self.operation}/{lock}",
            headers=bearer(actor or self.owner),
        )

    def mine(self, actor=None):
        response = self.client.get("/bookings/me", headers=bearer(actor or self.owner))
        assert response.status_code == 200, response.text
        return response.json()["bookings"]


@pytest.fixture
def api(db, make_app):
    app = make_app()
    app.dependency_overrides[get_connection] = lambda: db
    with TestClient(app) as client:
        yield BookingApi(client, court_id(db), create_player(db))


@pytest.mark.parametrize("headcount", [1, 4, 9])
def test_ac09_quote_and_atomic_conversion(api, db, headcount):
    started = api.start()
    assert started.status_code == 200, started.text
    quote = started.json()
    lock = quote["lock_id"]
    assert (quote["total"], quote["slot_prices"], quote["peak_slots"]) == (
        270000,
        [120000, 150000],
        [False, True],
    )
    assert api.mine() == []
    response = api.confirm(lock, headcount=headcount)
    assert response.status_code == 201, response.text
    booking = response.json()
    assert (booking["id"], booking["headcount"], booking["total_price"], booking["status"]) == (
        lock,
        headcount,
        270000,
        "confirmed",
    )
    assert api.confirm(lock).status_code == 409
    assert api.release(lock).status_code == 204
    assert api.mine() == [booking]
    assert api.mine(create_player(db)) == []
    assert slots_by_hour(api.client, api.court)[16]["status"] == "booked"
    row = db.execute(
        text("""
        select c.kind, c.status, c.expires_at, s.converted_at
        from public.court_claims c join public.soft_locks s on c.id = s.claim_id
        where c.id = :id
        """),
        {"id": lock},
    ).one()
    assert tuple(row) == ("booking", "active", None, at(10))


@pytest.mark.parametrize(
    ("start", "end", "reason"),
    [
        (9, 10, "in_past"),
        (10, 11, "in_past"),
        (21, 23, "outside_operating_hours"),
    ],
)
def test_ac11_invalid_interval(api, start, end, reason):
    response = api.start(start, end)
    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["code"] == reason
    assert response.json()["error"]["fields"][0]["field"] == "start"
    assert api.mine() == []


def test_uc14_reports_unknown_court_and_reversed_interval_by_field(api):
    api.court = 2**63 - 1
    unknown = api.start()
    assert unknown.status_code == 422
    assert [(item["field"], item["code"]) for item in unknown.json()["error"]["fields"]] == [
        ("court_id", "not_found"),
    ]
    api.court = api.client.get("/courts").json()[0]["id"]
    reversed_interval = api.start(18, 17)
    assert reversed_interval.status_code == 422
    assert [
        (item["field"], item["code"]) for item in reversed_interval.json()["error"]["fields"]
    ] == [("end", "not_after_start")]


def test_ac11_recheck_suspension_and_price_without_consuming_lock(api, db):
    quote = api.start().json()
    lock = quote["lock_id"]
    for invalid in (0, 1.5, True):
        assert api.confirm(lock, headcount=invalid).status_code == 422
    db.execute(
        text("update public.courts set status = 'suspended' where id = :id"), {"id": api.court}
    )
    rejected = api.confirm(lock)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["fields"][0]["code"] == "court_suspended"
    assert rejected.json()["error"]["fields"][0]["field"] == "court_id"
    db.execute(text("update public.courts set status = 'active' where id = :id"), {"id": api.court})
    db.execute(text("update public.venues set base_price = 130000 where id = 1"))
    revised = api.confirm(lock)
    assert revised.status_code == 409
    assert revised.json()["error"]["code"] == "price_changed"
    assert revised.json()["error"]["quote"]["total"] == 280000
    assert api.mine() == []
    assert api.start().json()["expires_at"] == quote["expires_at"]
    assert api.confirm(lock, total=280000).status_code == 201


def test_ac11_confirmed_booking_blocks_overlap_but_allows_adjacent_slot(api, db):
    add_booking(db, add_claim(db, api.court, create_player(db), 18, 19, "booking"))
    assert api.start(17, 19).status_code == 409
    assert api.start(17, 18).status_code == 200


@pytest.mark.parametrize(("use_owner", "end"), [(True, 21), (True, 20), (False, 21)])
def test_ac12_own_or_other_recruitment_hold_blocks_f03(api, db, use_owner, end):
    owner = api.owner if use_owner else create_player(db)
    claim = add_claim(db, api.court, owner, 19, 21, "temporary_hold", expires_at=at(12))
    response = api.start(19, end)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "interval_taken"
    assert api.mine() == []
    assert db.execute(
        text(
            "select id, kind, status from public.court_claims where court_id = :id"
            " and period && tstzrange(:start, :end, '[)')"
        ),
        {"id": api.court, "start": at(19), "end": at(21)},
    ).all() == [(claim, "temporary_hold", "active")]


def test_ac13_expiry_at_boundary_and_no_extension(api, frozen_clock):
    quote = api.start().json()
    frozen_clock.set(at(10, 14, 59))
    assert slots_by_hour(api.client, api.court)[16]["held_kind"] == "soft_lock"
    assert api.start().json()["expires_at"] == quote["expires_at"]
    frozen_clock.set(at(10, 15))
    assert slots_by_hour(api.client, api.court)[16]["status"] == "available"
    assert api.confirm(quote["lock_id"]).json()["error"]["code"] == "lock_expired"
    assert api.start().status_code == 409
    api.operation = uuid4()
    assert api.start().status_code == 200  # expired row is cleaned before inserting the new lock


def test_ac14_owner_operation_and_release(api, db):
    assert api.client.get("/bookings/me").status_code == 401
    stranger = create_player(db)
    other = BookingApi(api.client, api.court, stranger)
    quote = api.start().json()
    lock = quote["lock_id"]
    assert other.start().status_code == 409
    assert api.confirm(lock, actor=stranger).status_code == 403
    assert api.confirm(lock, operation=uuid4()).status_code == 404
    assert api.release(lock, actor=stranger).status_code == 403
    assert slots_by_hour(api.client, api.court)[16]["status"] == "held"
    assert api.release(lock).status_code == 204
    assert api.confirm(lock).status_code == 409
    assert api.mine() == []
    assert slots_by_hour(api.client, api.court)[16]["status"] == "available"
    assert other.start().status_code == 200


def test_nfr08_exactly_one_of_fifty_parallel_requests_commits(db_engine, make_app):
    app = make_app()
    app.state.engine = db_engine
    with db_engine.begin() as connection:
        court = connection.execute(
            text("insert into public.courts (name) values (:name) returning id"),
            {"name": f"Concurrent {uuid4()}"},
        ).scalar_one()
        players = [create_player(connection) for _ in range(50)]

    async def compete():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return await asyncio.gather(
                *(
                    client.put(
                        f"/booking-attempts/{uuid4()}",
                        json=interval(court, 18, 19),
                        headers=bearer(player),
                    )
                    for player in players
                )
            )

    try:
        responses = asyncio.run(compete())
        assert sorted(item.status_code for item in responses) == [200] + [409] * 49
        assert {item.json()["error"]["code"] for item in responses if item.status_code == 409} == {
            "interval_taken"
        }
        with db_engine.connect() as connection:
            rows = connection.execute(
                text("select kind, status from public.court_claims where court_id = :id"),
                {"id": court},
            ).all()
            assert rows == [("soft_lock", "active")]
    finally:
        with db_engine.begin() as connection:
            connection.execute(
                text(
                    "delete from public.soft_locks where claim_id in"
                    " (select id from public.court_claims where court_id = :id)"
                ),
                {"id": court},
            )
            connection.execute(
                text("delete from public.court_claims where court_id = :id"), {"id": court}
            )
            connection.execute(text("delete from public.courts where id = :id"), {"id": court})
            connection.execute(
                text("delete from public.user_profiles where id = any(:ids)"), {"ids": players}
            )
            connection.execute(
                text("delete from auth.users where id = any(:ids)"), {"ids": players}
            )
