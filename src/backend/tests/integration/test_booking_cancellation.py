"""UC-06, AC-15 to AC-17 and concurrent cancellations against PostgreSQL."""

import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.database import get_connection
from tests.integration.conftest import court_id, create_player
from tests.integration.test_booking_api import bearer
from tests.integration.test_courts_api import add_claim, at, slots_by_hour

pytestmark = pytest.mark.db


def create_admin(db, name: str) -> UUID:
    account = create_player(db, display_name=name)
    db.execute(
        text(
            "update public.user_profiles set role = 'admin', phone = null, skill_level = null"
            " where id = :id"
        ),
        {"id": account},
    )
    return account


def create_booking(db, court: int, owner: UUID, source: str = "web") -> int:
    booking = add_claim(db, court, owner, 18, 19, "booking")
    db.execute(
        text(
            "insert into public.bookings"
            " (claim_id, source, headcount, total_price, confirmed_at, customer_name,"
            " customer_contact) values (:id, :source, 4, 150000, :confirmed, :name, :contact)"
        ),
        {
            "id": booking,
            "source": source,
            "confirmed": at(9),
            "name": "External customer" if source != "web" else None,
            "contact": "0909000000" if source != "web" else None,
        },
    )
    return booking


@pytest.fixture
def api(db, make_app):
    app = make_app()
    app.dependency_overrides[get_connection] = lambda: db
    with TestClient(app) as client:
        yield client


def cancel(api, booking: int, actor: UUID):
    return api.post(f"/bookings/{booking}/cancel", headers=bearer(actor))


@pytest.mark.parametrize("source", ["web", "telephone", "counter", "other"])
def test_ac15_cancel_at_deadline_then_replay_after_it(api, db, frozen_clock, source):
    owner = create_player(db) if source == "web" else create_admin(db, "Entered by")
    actor = owner if source == "web" else create_admin(db, "Canceled by")
    court = court_id(db)
    booking = create_booking(db, court, owner, source)

    frozen_clock.set(at(12))
    view = api.get(f"/bookings/{booking}", headers=bearer(actor)).json()
    assert view["can_cancel"] is True
    assert view["cancellation_deadline"] == at(12).isoformat()
    first = cancel(api, booking, actor)
    assert first.status_code == 200, first.text
    result = first.json()
    assert (result["status"], result["canceled_at"], result["canceled_by"]) == (
        "canceled",
        at(12).isoformat(),
        str(actor),
    )
    assert result["confirmed_at"] == at(9).isoformat()
    assert result["total_price"] == 150000 and result["can_cancel"] is False
    assert slots_by_hour(api, court)[18]["status"] == "available"
    frozen_clock.set(at(12, 0, 1))
    repeated_by = actor if source == "web" else create_admin(db, "Second admin")
    repeat = cancel(api, booking, repeated_by)
    # PA4 TC-03: the repeat after the deadline returns the stored result, no new cancellation.
    assert repeat.status_code == 200
    assert repeat.json() == result
    assert db.execute(
        text("select canceled_at, canceled_by from public.bookings where claim_id = :id"),
        {"id": booking},
    ).one() == (at(12), actor)
    if source != "web":
        listing = api.get("/bookings/external", headers=bearer(actor))
        assert listing.status_code == 200
        external = next(row for row in listing.json()["bookings"] if row["id"] == booking)
        assert external["entered_by_name"] == "Entered by"
        assert external["canceled_by_name"] == "Canceled by"
        assert external["customer_name"] == "External customer"
        assert external["source"] == source


@pytest.mark.parametrize("case", ["late_player", "late_admin", "stranger", "admin", "customer"])
def test_ac16_late_or_unauthorized_request_preserves_booking(api, db, frozen_clock, case):
    external = case in {"late_admin", "customer"}
    owner = create_admin(db, "Entering admin") if external else create_player(db)
    court = court_id(db)
    booking = create_booking(db, court, owner, "telephone" if external else "web")
    if case.startswith("late"):
        actor = owner
        frozen_clock.set(at(12, 0, 1))
    else:
        actor = (
            create_admin(db, "Unrelated admin")
            if case == "admin"
            else create_player(db, display_name="External customer")
        )
        frozen_clock.set(at(11, 59, 59))

    response = cancel(api, booking, actor)
    if case.startswith("late"):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "cancellation_deadline_passed"
    else:
        assert response.status_code == 403
        assert api.get(f"/bookings/{booking}", headers=bearer(actor)).status_code == 403
    assert api.post(f"/bookings/{booking}/cancel").status_code == 401
    assert api.get("/bookings/external", headers=bearer(create_player(db))).status_code == 403
    assert slots_by_hour(api, court)[18]["status"] == "booked"
    assert db.execute(
        text("select canceled_at, canceled_by from public.bookings where claim_id = :id"),
        {"id": booking},
    ).one() == (None, None)


def test_ac17_linked_booking_closes_post_and_invalidates_only_pending(api, db):
    owner = create_player(db)
    booking = create_booking(db, court_id(db), owner)
    post = db.execute(
        text("""
        insert into public.recruitment_posts (
            claim_id, title, skill_min, skill_max, host_group_headcount,
            additional_places, approved_headcount
        ) values (:booking, 'Badminton', 2, 4, 1, 3, 2) returning id
        """),
        {"booking": booking},
    ).scalar_one()
    players = [create_player(db) for _ in range(3)]
    for player, state in zip(players, ("approved", "approved", "pending"), strict=True):
        db.execute(
            text("""
            insert into public.join_requests (
                post_id, requester_id, group_size, skill_snapshot, group_skill_min,
                group_skill_max, status, decided_at
            ) values (:post, :user, 1, 3, 3, 3, :status, :decided)
            """),
            {
                "post": post,
                "user": player,
                "status": state,
                "decided": at(9) if state == "approved" else None,
            },
        )

    response = cancel(api, booking, owner)
    assert response.status_code == 200
    assert response.json()["from_recruitment"] is True and response.json()["status"] == "canceled"
    for player in players[:2]:
        view = api.get(f"/posts/{post}", headers=bearer(player))
        assert view.status_code == 200, view.text
        assert (view.json()["court_status"], view.json()["recruitment_status"]) == (
            "court_canceled",
            "closed",
        )
    # PA3 5.2.5: booking + canceled is Court Canceled, which implies Closed (BR-19).
    assert db.execute(
        text(
            "select c.kind, c.status, p.approved_headcount from public.recruitment_posts p"
            " join public.court_claims c on c.id = p.claim_id where p.id = :id"
        ),
        {"id": post},
    ).one() == ("booking", "canceled", 2)
    assert db.execute(
        text("select status, decided_at from public.join_requests where post_id = :id order by id"),
        {"id": post},
    ).all() == [("approved", at(9)), ("approved", at(9)), ("invalid", at(10))]


def test_replay_checks_owner_and_suspended_court_does_not_reopen(api, db):
    court = court_id(db)
    owner = create_player(db)
    booking = create_booking(db, court, owner)
    db.execute(text("update public.courts set status = 'suspended' where id = :id"), {"id": court})
    assert cancel(api, booking, owner).status_code == 200
    assert slots_by_hour(api, court)[18]["unavailable_reason"] == "suspended"
    assert cancel(api, booking, create_player(db)).status_code == 403
    assert cancel(api, booking, create_admin(db, "Admin")).status_code == 403


def test_nfr08_parallel_admin_cancellations_record_one_result(db_engine, make_app):
    """PA4 TC-08: 12 concurrent cancellations of one booking record exactly one cancellation."""
    app = make_app()
    app.state.engine = db_engine
    with db_engine.begin() as db:
        court = db.execute(
            text("insert into public.courts (name) values (:name) returning id"),
            {"name": f"Cancel race {uuid4()}"},
        ).scalar_one()
        admins = [create_admin(db, f"Test admin {index}") for index in range(2)]
        booking = create_booking(db, court, admins[0], "counter")

    async def compete():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return await asyncio.gather(
                *(
                    client.post(f"/bookings/{booking}/cancel", headers=bearer(admins[index % 2]))
                    for index in range(12)
                )
            )

    try:
        responses = asyncio.run(compete())
        assert all(response.status_code == 200 for response in responses)
        first = responses[0].json()
        assert all(response.json() == first for response in responses)
        assert first["canceled_by"] in [str(admin) for admin in admins]
        with db_engine.connect() as db:
            records = db.execute(
                text(
                    "select s.status, b.canceled_at, b.canceled_by from public.bookings b"
                    " join public.court_claims s on s.id = b.claim_id where s.id = :id"
                ),
                {"id": booking},
            ).all()
            assert records == [("canceled", at(10), UUID(first["canceled_by"]))]
    finally:
        with db_engine.begin() as db:
            db.execute(text("delete from public.bookings where claim_id = :id"), {"id": booking})
            db.execute(text("delete from public.court_claims where id = :id"), {"id": booking})
            db.execute(text("delete from public.courts where id = :id"), {"id": court})
            db.execute(
                text("delete from public.user_profiles where id = any(:ids)"), {"ids": admins}
            )
            db.execute(text("delete from auth.users where id = any(:ids)"), {"ids": admins})
