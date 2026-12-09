"""F02 public endpoints against PostgreSQL (UC-04; FR-07-FR-09; AC-07, AC-08, AC-19; NFR-15).

The API runs on the test's own connection, so the rows inserted here are visible to it and are
rolled back afterwards (docs/test/test-conventions.md).
"""

from collections.abc import Iterator
from datetime import datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.core.clock import BUSINESS_TZ, FrozenClock
from app.repositories.database import get_connection
from tests.integration.conftest import court_id, create_player

pytestmark = pytest.mark.db

DAY = "2026-12-08"  # the frozen clock's date (10:00 on 08/12/2026)


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, 8, hour, minute, second, tzinfo=BUSINESS_TZ)


@pytest.fixture
def api(make_app, db: Connection) -> Iterator[TestClient]:
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    yield TestClient(app)


def add_claim(
    db: Connection,
    court: int,
    owner: UUID,
    start: int,
    end: int,
    kind: str,
    *,
    expires_at: datetime | None = None,
    status: str = "active",
    created_at: datetime | None = None,
) -> int:
    return db.execute(
        text(
            "insert into public.court_claims"
            " (court_id, owner_id, period, kind, status, expires_at, created_at)"
            " values (:court, :owner, tstzrange(:start, :end, '[)'), :kind, :status,"
            "         :expires_at, :created_at) returning id"
        ),
        {
            "court": court,
            "owner": owner,
            "start": at(start),
            "end": at(end),
            "kind": kind,
            "status": status,
            "expires_at": expires_at,
            "created_at": created_at or at(7),
        },
    ).scalar_one()


def add_booking(
    db: Connection,
    claim: int,
    source: str = "web",
    *,
    customer_name: str | None = None,
    customer_contact: str | None = None,
    confirmed_at: datetime | None = None,
    canceled_at: datetime | None = None,
    canceled_by: UUID | None = None,
) -> None:
    # confirmed_at is set like add_claim's created_at: the column's default now() reads the real
    # clock, so a fixed canceled_at would fall before it once that date has passed (#225).
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price,"
            " customer_name, customer_contact, confirmed_at, canceled_at, canceled_by)"
            " values (:claim, :source, 4, 150000, :name, :contact, :confirmed_at,"
            "         :canceled_at, :canceled_by)"
        ),
        {
            "claim": claim,
            "source": source,
            "name": customer_name,
            "contact": customer_contact,
            "confirmed_at": confirmed_at or at(7),
            "canceled_at": canceled_at,
            "canceled_by": canceled_by,
        },
    )


def slots_by_hour(api: TestClient, court: int) -> dict[int, dict]:
    response = api.get("/schedule", params={"date": DAY, "court_id": court})
    assert response.status_code == 200, response.text
    slots = response.json()["courts"][0]["slots"]
    return {datetime.fromisoformat(s["start"]).hour: s for s in slots}


def test_ac07_every_slot_has_one_label_and_no_private_data(api: TestClient, db: Connection) -> None:
    owner = create_player(db, display_name="Owner Name")
    court = court_id(db, "Court 1")
    add_claim(db, court, owner, 18, 19, "temporary_hold", expires_at=at(12))
    add_claim(db, court, owner, 19, 20, "soft_lock", expires_at=at(10, 15), created_at=at(10))
    add_booking(db, add_claim(db, court, owner, 20, 21, "booking"))
    add_booking(
        db,
        add_claim(db, court, owner, 21, 22, "booking"),
        source="telephone",
        customer_name="Khach Goi Dien",
        customer_contact="0909 123 456",
    )
    canceled = add_claim(db, court, owner, 17, 18, "booking", status="canceled")
    add_booking(db, canceled, canceled_at=at(8), canceled_by=owner)

    response = api.get("/schedule", params={"date": DAY, "court_id": court})
    by_hour = slots_by_hour(api, court)

    assert len(by_hour) == 17  # 05:00-22:00, one label per slot
    assert (by_hour[18]["status"], by_hour[18]["held_kind"]) == ("held", "recruitment_hold")
    assert (by_hour[19]["status"], by_hour[19]["held_kind"]) == ("held", "soft_lock")
    assert by_hour[20]["status"] == "booked"
    assert by_hour[21]["status"] == "booked"  # external bookings block as web bookings do
    assert by_hour[17]["status"] == "available"  # a canceled booking no longer blocks
    assert by_hour[11]["status"] == "available"
    assert (by_hour[9]["status"], by_hour[9]["unavailable_reason"]) == ("unavailable", "past")
    assert by_hour[10]["status"] == "unavailable"  # starts at server time: not later than now
    assert {(h, s["price"]) for h, s in by_hour.items() if h in (16, 17, 20, 21)} == {
        (16, 120000),
        (17, 150000),
        (20, 150000),
        (21, 120000),
    }
    body = response.text
    for private in (
        str(owner),
        "Owner Name",
        "Khach Goi Dien",
        "0909 123 456",
        "owner",
        "customer",
    ):
        assert private not in body  # BR-16, NFR-15


def test_ac08_an_expired_hold_frees_the_slot_without_a_background_job(
    api: TestClient, db: Connection, frozen_clock: FrozenClock
) -> None:
    court = court_id(db, "Court 2")
    add_claim(db, court, create_player(db), 19, 20, "temporary_hold", expires_at=at(13))

    frozen_clock.set(at(12, 59, 59))
    assert slots_by_hour(api, court)[19]["status"] == "held"
    frozen_clock.set(at(13))
    assert slots_by_hour(api, court)[19]["status"] == "available"
    stored = db.execute(
        text("select status from public.court_claims where court_id = :c"), {"c": court}
    )
    assert stored.scalar_one() == "active"  # nothing was rewritten by the read


def test_ac19_a_suspended_court_keeps_its_booking_and_blocks_free_slots(
    api: TestClient, db: Connection
) -> None:
    court = court_id(db, "Court 3")
    add_booking(db, add_claim(db, court, create_player(db), 18, 19, "booking"))
    db.execute(text("update public.courts set status = 'suspended' where id = :c"), {"c": court})

    by_hour = slots_by_hour(api, court)
    assert by_hour[18]["status"] == "booked"
    assert (by_hour[19]["status"], by_hour[19]["unavailable_reason"]) == (
        "unavailable",
        "suspended",
    )
    assert api.get(f"/courts/{court}").json()["status"] == "suspended"


def test_venue_courts_and_whole_day_schedule(api: TestClient) -> None:
    # FR-07 with the base configuration (PA4 Table 2.5d).
    venue = api.get("/venue").json()
    assert (venue["opening_time"], venue["closing_time"], venue["base_price"]) == (
        "05:00",
        "22:00",
        120000,
    )
    assert venue["price_rules"] == [{"start": "17:00", "end": "21:00", "price": 150000}]
    assert venue["time_zone"] == "Asia/Ho_Chi_Minh" and venue["slot_minutes"] == 60

    courts = api.get("/courts").json()
    assert [c["name"] for c in courts] == ["Court 1", "Court 2", "Court 3", "Court 4"]
    assert set(courts[0]) == {"id", "name", "description", "status"}

    day = api.get("/schedule", params={"date": DAY}).json()
    assert day["date"] == DAY
    assert [c["court"]["name"] for c in day["courts"]] == [
        "Court 1",
        "Court 2",
        "Court 3",
        "Court 4",
    ]
    assert all(c["available_slots"] == 11 for c in day["courts"])  # 11:00-21:00 at 10:00
    first = day["courts"][0]["slots"][0]
    assert (
        first["start"] == "2026-12-08T05:00:00+07:00"
        and first["end"] == "2026-12-08T06:00:00+07:00"
    )


def test_default_date_is_today_on_the_server_clock(api: TestClient) -> None:
    assert api.get("/schedule").json()["date"] == DAY


def test_invalid_requests(api: TestClient) -> None:
    assert api.get("/courts/9999").status_code == 404
    assert api.get("/schedule", params={"court_id": 9999}).status_code == 404
    bad_date = api.get("/schedule", params={"date": "2026-13-01"})
    assert bad_date.status_code == 422
    assert bad_date.json()["error"]["fields"][0]["field"] == "date"
    assert api.get("/schedule", params={"court_id": 0}).status_code == 422
    assert api.get("/courts/abc").status_code == 422
