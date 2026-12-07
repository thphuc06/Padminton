"""F10/UC-16 acceptance tests against the event triggers and player API."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.database import get_connection
from tests.integration.conftest import court_id, create_player
from tests.integration.test_booking_api import BookingApi
from tests.integration.test_booking_cancellation import create_admin
from tests.integration.test_facility_api import external_payload, lock_external
from tests.integration.test_join_requests_api import decide, send
from tests.integration.test_posts_api import at, bearer, create

pytestmark = pytest.mark.db
INBOX = "/me/notifications"
WARNINGS = INBOX + "/hold-warnings"


@pytest.fixture
def api(make_app, db):
    app = make_app()
    app.dependency_overrides[get_connection] = lambda: db
    return TestClient(app)


def inbox(api: TestClient, player: UUID) -> list[dict]:
    response = api.get(INBOX, headers=bearer(player))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def test_ac49_request_decisions_are_private_unread_and_marked_once(api, db, frozen_clock):
    frozen_clock.set(at(10))
    host, second_host, requester, other = [create_player(db) for _ in range(4)]
    admin = create_admin(db, "Facility admin")
    first_post = create(api, host, court_id(db, "Court 1"))
    second_post = create(api, second_host, court_id(db, "Court 2"))
    assert first_post.status_code == 201, first_post.text
    assert second_post.status_code == 201, second_post.text
    post = first_post.json()["id"]
    another = second_post.json()["id"]
    approved = send(api, post, requester).json()["id"]
    rejected = send(api, another, requester).json()["id"]
    assert inbox(api, requester) == []

    assert decide(api, post, approved, host).json()["status"] == "approved"
    frozen_clock.set(at(10, 1))
    assert decide(api, another, rejected, second_host, "reject").json()["status"] == "rejected"
    replay = decide(api, post, approved, host)
    assert replay.status_code == 200, replay.text
    assert replay.json()["status"] == "approved"

    newer, notice = inbox(api, requester)
    assert (newer["kind"], newer["post_id"], newer["read_at"]) == (
        "request_rejected",
        another,
        None,
    )
    assert (notice["kind"], notice["post_id"], notice["read_at"]) == (
        "request_approved",
        post,
        None,
    )
    assert notice["created_at"] == at(10).isoformat()
    assert notice["post_title"] == "Friday doubles"
    assert notice["group_size"] == 1
    assert set(notice) == {
        "id",
        "kind",
        "created_at",
        "read_at",
        "post_id",
        "post_title",
        "group_size",
        "booking_id",
        "court_name",
        "start",
        "end",
    }
    path = f"{INBOX}/{notice['id']}/read"
    assert api.get(INBOX).status_code == 401
    assert api.get(INBOX, headers=bearer(admin)).status_code == 403
    for account in (other, host):
        assert inbox(api, account) == []
        assert api.post(path, headers=bearer(account)).status_code == 404
    assert inbox(api, requester)[1]["read_at"] is None

    frozen_clock.set(at(10, 2))
    opened = api.post(path, headers=bearer(requester))
    assert opened.status_code == 200, opened.text
    read_notice = {**notice, "read_at": at(10, 2).isoformat()}
    assert opened.json() == read_notice
    frozen_clock.set(at(10, 3))
    assert api.post(path, headers=bearer(requester)).json() == read_notice
    assert inbox(api, requester) == [newer, read_notice]


@pytest.mark.parametrize("convert_to_booking", [False, True])
def test_ac50_warning_window_and_converted_hold(api, db, frozen_clock, convert_to_booking):
    frozen_clock.set(at(10))
    host, other = [create_player(db) for _ in range(2)]
    response = create(api, host, court_id(db), start=19, end=21)
    assert response.status_code == 201, response.text
    post = response.json()

    def warnings(player, instant):
        frozen_clock.set(instant)
        response = api.get(WARNINGS, headers=bearer(player))
        assert response.status_code == 200, response.text
        assert response.json()["server_time"] == instant.isoformat()
        return response.json()["warnings"]

    assert warnings(host, at(12, 29, 59)) == []
    active = warnings(host, at(12, 30))
    assert active == [
        {
            "post_id": post["id"],
            "post_title": "Friday doubles",
            "expires_at": at(13).isoformat(),
        }
    ]
    assert warnings(other, at(12, 30)) == []
    assert inbox(api, host) == []
    if not convert_to_booking:
        assert warnings(host, at(12, 59, 59)) == active
        assert warnings(host, at(13)) == []
        assert inbox(api, host) == []
        return

    claim = db.execute(
        text("select claim_id from public.recruitment_posts where id = :id"),
        {"id": post["id"]},
    ).scalar_one()
    db.execute(
        text("update public.court_claims set kind = 'booking', expires_at = null where id = :id"),
        {"id": claim},
    )
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)"
            " values (:id, 'web', 4, 300000, :now)"
        ),
        {"id": claim, "now": at(12, 30)},
    )
    assert warnings(host, at(12, 30)) == []
    (notice,) = inbox(api, host)
    assert (notice["kind"], notice["booking_id"], notice["created_at"]) == (
        "booking_confirmed",
        claim,
        at(12, 30).isoformat(),
    )


def test_fr50_direct_confirmation_records_once_for_the_owner(api, db):
    player, other = [create_player(db) for _ in range(2)]
    bookings = BookingApi(api, court_id(db), player)
    quote = bookings.start().json()
    lock = quote["lock_id"]
    assert inbox(api, player) == []
    assert bookings.confirm(lock, total=1).status_code == 409
    assert inbox(api, player) == []

    booked = bookings.confirm(lock, total=quote["total"])
    assert booked.status_code == 201, booked.text
    assert bookings.confirm(lock).status_code == 409
    (notice,) = inbox(api, player)
    assert notice["kind"] == "booking_confirmed"
    assert notice["booking_id"] == booked.json()["id"]
    assert notice["start"] == booked.json()["start"]
    assert notice["read_at"] is None
    assert inbox(api, other) == []


def test_external_booking_does_not_record_a_player_notification(api, db):
    admin = create_admin(db, "Facility admin")
    operation, locked = lock_external(api, admin, court_id(db))
    assert locked.status_code == 200, locked.text
    quote = locked.json()
    booked = api.post(
        f"/admin/booking-attempts/{quote['lock_id']}/confirm",
        headers=bearer(admin),
        json=external_payload(operation, quote["total"]),
    )
    assert booked.status_code == 201, booked.text
    assert (
        db.execute(
            text("select id from public.notifications where booking_claim_id = :booking"),
            {"booking": booked.json()["id"]},
        ).scalar_one_or_none()
        is None
    )
