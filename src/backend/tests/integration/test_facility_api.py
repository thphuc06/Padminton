"""F05 AC-18 to AC-25 against the common court claims and booking tables."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.database import get_connection
from tests.integration.conftest import court_id, create_player
from tests.integration.test_booking_api import bearer, interval
from tests.integration.test_booking_cancellation import cancel, create_admin, create_booking
from tests.integration.test_courts_api import DAY, add_booking, add_claim, at, slots_by_hour

pytestmark = pytest.mark.db


@pytest.fixture
def api(make_app, db):
    app = make_app()
    app.dependency_overrides[get_connection] = lambda: db
    return TestClient(app)


def lock_external(api, actor, court, start=18, end=19, operation=None):
    operation = operation or uuid4()
    response = api.put(
        f"/admin/booking-attempts/{operation}",
        headers=bearer(actor),
        json=interval(court, start, end),
    )
    return operation, response


def external_payload(operation, total, source="telephone"):
    return {
        "operation_id": str(operation),
        "accepted_total": total,
        "headcount": 4,
        "source": source,
        "customer_name": "  External customer  ",
        "customer_contact": "0912345678",
    }


def test_ac18_save_court_hours_and_prices(api, db):
    admin = bearer(create_admin(db, "Entering admin"))
    court = api.post(
        "/admin/courts",
        headers=admin,
        json={"name": " Court 5 ", "description": " New court "},
    )
    assert court.status_code == 201, court.text
    assert court.json()["name"] == "Court 5"
    assert court.json()["description"] == "New court"
    assert api.post("/admin/courts", headers=admin, json={"name": "court 5"}).status_code == 422

    hours = api.put(
        "/admin/hours", headers=admin, json={"opening_time": "05:00", "closing_time": "22:00"}
    )
    assert hours.status_code == 200, hours.text
    prices = {
        "base_price": 120000,
        "price_rules": [{"start": "17:00", "end": "21:00", "price": 150000}],
    }
    saved = api.put("/admin/prices", headers=admin, json=prices)
    assert saved.status_code == 200, saved.text
    schedule = api.get("/schedule", params={"date": DAY}).json()["courts"]
    assert len(schedule) == 5
    for item in schedule:
        assert [slot["price"] for slot in item["slots"]] == [120000] * 12 + [150000] * 4 + [120000]

    prices["price_rules"].append({"start": "20:00", "end": "22:00", "price": 140000})
    rejected = api.put("/admin/prices", headers=admin, json=prices)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["fields"][0]["code"] == "overlapping_prices"
    assert api.get("/venue").json()["price_rules"] == saved.json()["price_rules"]


def test_ac19_suspension_and_reactivation_preserve_existing_claims(api, db):
    admin = create_admin(db, "Entering admin")
    player = create_player(db)
    court = court_id(db)
    booking = create_booking(db, court, player)
    hold = add_claim(db, court, player, 20, 21, "temporary_hold", expires_at=at(15))
    operation, locked = lock_external(api, admin, court, 19, 20)
    assert locked.status_code == 200, locked.text
    url = f"/admin/courts/{court}"
    assert api.put(
        url, headers=bearer(admin), json={"name": "Court 1", "status": "suspended"}
    ).is_success
    quote = locked.json()
    rejected = api.post(
        f"/admin/booking-attempts/{quote['lock_id']}/confirm",
        headers=bearer(admin),
        json=external_payload(operation, quote["total"]),
    )
    assert rejected.status_code == 422
    assert rejected.json()["error"]["fields"][0]["code"] == "court_suspended"
    assert (
        api.delete(
            f"/admin/booking-attempts/{operation}/{quote['lock_id']}", headers=bearer(admin)
        ).status_code
        == 204
    )
    assert slots_by_hour(api, court)[19]["unavailable_reason"] == "suspended"
    for result in (
        api.put(
            f"/booking-attempts/{uuid4()}", headers=bearer(player), json=interval(court, 19, 20)
        ),
        lock_external(api, admin, court, 19, 20)[1],
        api.post(
            "/posts",
            headers=bearer(player),
            data={
                **interval(court, 19, 20),
                "title": "Session",
                "host_group_headcount": 2,
                "additional_places": 2,
                "skill_min": 1,
                "skill_max": 4,
            },
        ),
    ):
        assert result.status_code == 422, result.text
        assert result.json()["error"]["fields"][0]["code"] == "court_suspended"

    assert api.put(
        url, headers=bearer(admin), json={"name": "Court 1", "status": "active"}
    ).is_success
    slots = slots_by_hour(api, court)
    assert [slots[h]["status"] for h in (18, 19, 20)] == ["booked", "available", "held"]
    details = api.get(f"/admin/bookings/{booking}", headers=bearer(admin)).json()
    assert details["total_price"] == 150000 and details["status"] == "confirmed"
    entries = api.get("/admin/schedule", headers=bearer(admin), params={"court_id": court}).json()
    assert (
        next(e for e in entries["entries"] if e["id"] == hold)["expires_at"] == at(15).isoformat()
    )


def test_ac20_hours_report_confirmed_external_and_hold_conflicts(api, db):
    admin = create_admin(db, "Entering admin")
    player = create_player(db)
    court = court_id(db)
    early = add_claim(db, court, player, 11, 12, "temporary_hold", expires_at=at(10, 30))
    late = add_claim(db, court, admin, 21, 22, "booking")
    add_booking(db, late, "counter", customer_name="Customer")
    response = api.put(
        "/admin/hours",
        headers=bearer(admin),
        json={"opening_time": "12:00", "closing_time": "21:00"},
    )
    assert response.status_code == 422, response.text
    fields = response.json()["error"]["fields"]
    assert [field["code"] for field in fields] == ["occupied_interval"] * 2
    assert all("Court 1" in field["message"] for field in fields)
    assert "11:00-12:00" in fields[0]["message"] and "21:00-22:00" in fields[1]["message"]
    assert api.get("/venue").json()["closing_time"] == "22:00"
    entries = api.get("/admin/schedule", headers=bearer(admin)).json()["entries"]
    assert [entry["id"] for entry in entries] == [early, late]


def test_ac21_schedule_filter_and_current_web_contact(api, db):
    admin = create_admin(db, "Entering admin")
    player = create_player(db, display_name="Web booker")
    other = create_player(db)
    court, second = court_id(db), court_id(db, "Court 2")
    web = create_booking(db, court, player)
    second_web = create_booking(db, second, player)
    external = add_claim(db, court, admin, 17, 18, "booking")
    add_booking(db, external, "counter", customer_name="External customer")
    canceled = add_claim(db, court, player, 16, 17, "booking", status="canceled")
    add_booking(db, canceled)
    hold = add_claim(db, court, player, 19, 20, "temporary_hold", expires_at=at(15))
    soft = add_claim(db, court, player, 20, 21, "soft_lock", expires_at=at(10, 15))
    add_claim(db, court, player, 21, 22, "soft_lock", expires_at=at(9))
    response = api.get("/admin/schedule", headers=bearer(admin), params={"date": DAY})
    assert response.status_code == 200, response.text
    entries = response.json()["entries"]
    assert [entry["id"] for entry in entries] == [canceled, external, web, hold, soft, second_web]
    assert [entry["kind"] for entry in entries[3:5]] == ["temporary_hold", "soft_lock"]
    assert entries[2]["owner_name"] == "Web booker"
    assert entries[1]["customer_name"] == "External customer" and entries[1]["headcount"] == 4
    filtered = api.get("/admin/schedule", headers=bearer(admin), params={"court_id": second}).json()
    assert [entry["id"] for entry in filtered["entries"]] == [second_web]

    db.execute(
        text("update public.user_profiles set phone = '0911111111' where id = :id"), {"id": player}
    )
    detail = api.get(f"/admin/bookings/{web}", headers=bearer(admin)).json()
    assert detail["owner_phone"] == "0911111111" and detail["can_cancel"] is False
    for url in ("/admin/schedule", "/admin/court-settings", f"/admin/bookings/{web}"):
        assert api.get(url).status_code == 401
        assert api.get(url, headers=bearer(other)).status_code == 403
    assert api.get(f"/bookings/{web}", headers=bearer(other)).status_code == 403
    assert "owner_phone" not in api.get(f"/bookings/{web}", headers=bearer(player)).json()


@pytest.mark.parametrize("source", ["telephone", "counter", "other"])
def test_ac22_and_ac25_external_quote_audit_privacy_and_cancellation(api, db, source):
    admin = create_admin(db, "Entering admin")
    canceler = create_admin(db, "Canceling admin")
    player = create_player(db)
    court = court_id(db)
    previous_accounts = db.execute(text("select count(*) from auth.users")).scalar_one()
    operation, started = lock_external(api, admin, court)
    assert started.status_code == 200, started.text
    quote = started.json()
    assert quote["expires_at"] == at(10, 15).isoformat()
    assert slots_by_hour(api, court)[18]["held_kind"] == "soft_lock"
    path = f"/admin/booking-attempts/{quote['lock_id']}/confirm"
    assert (
        api.post(
            path, headers=bearer(canceler), json=external_payload(operation, 150000)
        ).status_code
        == 403
    )
    assert (
        api.post(
            path, headers=bearer(admin), json=external_payload(operation, 150000, "web")
        ).status_code
        == 422
    )

    assert api.put(
        "/admin/prices",
        headers=bearer(admin),
        json={
            "base_price": 120000,
            "price_rules": [{"start": "17:00", "end": "21:00", "price": 160000}],
        },
    ).is_success
    changed = api.post(
        path, headers=bearer(admin), json=external_payload(operation, 150000, source)
    )
    assert changed.status_code == 409
    assert changed.json()["error"]["quote"]["total"] == 160000
    body = external_payload(operation, 160000, source)
    created = api.post(path, headers=bearer(admin), json=body)
    assert created.status_code == 201, created.text
    booking = created.json()
    assert booking["id"] == quote["lock_id"]
    assert booking["customer_name"] == "External customer"
    assert booking["confirmed_at"] == at(10).isoformat()
    assert api.post(path, headers=bearer(admin), json=body).json() == booking
    assert slots_by_hour(api, court)[18]["status"] == "booked"

    assert cancel(api, booking["id"], canceler).status_code == 200
    details_path = f"/admin/bookings/{booking['id']}"
    details = api.get(details_path, headers=bearer(admin)).json()
    assert details["status"] == "canceled" and details["source"] == source
    assert details["entered_by"] == str(admin) and details["canceled_by"] == str(canceler)
    assert (
        details["entered_by_name"] == "Entering admin"
        and details["canceled_by_name"] == "Canceling admin"
    )
    assert (
        details["canceled_at"] == at(10).isoformat() and details["customer_contact"] == "0912345678"
    )
    assert api.get(details_path).status_code == 401
    assert api.get(details_path, headers=bearer(player)).status_code == 403
    assert slots_by_hour(api, court)[18]["status"] == "available"
    public = api.get("/schedule", params={"date": DAY}).text
    assert all(
        private not in public for private in ("External customer", "Canceling admin", "0912345678")
    )
    assert db.execute(text("select count(*) from auth.users")).scalar_one() == previous_accounts


@pytest.mark.parametrize("kind", ["booking", "temporary_hold", "soft_lock"])
def test_ac23_no_override_or_player_access(api, db, kind):
    admin = create_admin(db, "Entering admin")
    player = create_player(db)
    court = court_id(db)
    expiry = None if kind == "booking" else at(11)
    add_claim(db, court, player, 18, 19, kind, expires_at=expiry)
    _, unauthorized = lock_external(api, player, court)
    assert unauthorized.status_code == 403
    _, taken = lock_external(api, admin, court)
    assert taken.status_code == 409
    assert taken.json()["error"]["code"] == "interval_taken"


def test_ac24_web_and_external_compete_for_one_booking(db_engine, make_app):
    app = make_app()
    app.state.engine = db_engine
    with db_engine.begin() as connection:
        court = connection.execute(
            text("insert into public.courts (name) values (:name) returning id"),
            {"name": f"Concurrent {uuid4()}"},
        ).scalar_one()
        admin = create_admin(connection, "Entering admin")
        player = create_player(connection)
    direct, external = uuid4(), uuid4()

    async def compete():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            web, outside = await asyncio.gather(
                client.put(
                    f"/booking-attempts/{direct}",
                    headers=bearer(player),
                    json=interval(court, 18, 19),
                ),
                client.put(
                    f"/admin/booking-attempts/{external}",
                    headers=bearer(admin),
                    json=interval(court, 18, 19),
                ),
            )
            assert sorted((web.status_code, outside.status_code)) == [200, 409]
            if web.is_success:
                quote = web.json()
                return await client.post(
                    f"/booking-attempts/{quote['lock_id']}/confirm",
                    headers=bearer(player),
                    json={
                        "operation_id": str(direct),
                        "accepted_total": quote["total"],
                        "headcount": 4,
                    },
                )
            quote = outside.json()
            return await client.post(
                f"/admin/booking-attempts/{quote['lock_id']}/confirm",
                headers=bearer(admin),
                json=external_payload(external, quote["total"]),
            )

    try:
        booked = asyncio.run(compete())
        assert booked.status_code == 201, booked.text
        with db_engine.connect() as connection:
            assert (
                connection.execute(
                    text(
                        "select count(*) from public.bookings b join public.court_claims c"
                        " on c.id = b.claim_id"
                        " where c.court_id = :court"
                    ),
                    {"court": court},
                ).scalar_one()
                == 1
            )
    finally:
        with db_engine.begin() as connection:
            for table in ("bookings", "soft_locks"):
                statement = (
                    f"delete from public.{table} where claim_id in"  # noqa: S608
                    " (select id from public.court_claims where court_id = :court)"
                )
                connection.execute(text(statement), {"court": court})
            connection.execute(
                text("delete from public.court_claims where court_id = :court"), {"court": court}
            )
            connection.execute(
                text("delete from public.courts where id = :court"), {"court": court}
            )
            actors = {"ids": [admin, player]}
            connection.execute(
                text("delete from public.user_profiles where id = any(:ids)"), actors
            )
            connection.execute(text("delete from auth.users where id = any(:ids)"), actors)
