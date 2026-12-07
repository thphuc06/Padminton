"""UC-10 and UC-11 acceptance cases against the real request and recruitment tables."""

from collections.abc import Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from app.core.clock import FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import JoinRequestStatus, Role
from app.repositories.accounts import SqlAccountRepository
from app.repositories.database import get_connection
from app.repositories.join_requests import SqlJoinRequestRepository
from app.repositories.posts import SqlPostRepository
from app.repositories.unit_of_work import UnitOfWork
from app.services.join_request_service import JoinRequestService
from tests.integration.concurrency import race
from tests.integration.conftest import court_id, create_player
from tests.integration.test_post_concurrency import FIELDS, service_on
from tests.integration.test_post_concurrency import at as race_at
from tests.integration.test_posts_api import at, bearer, create

pytestmark = pytest.mark.db


@pytest.fixture
def api(make_app, db: Connection, frozen_clock: FrozenClock) -> TestClient:
    frozen_clock.set(at(10))
    app = make_app()
    app.dependency_overrides[get_connection] = lambda: db
    return TestClient(app)


@pytest.fixture
def host(db: Connection) -> UUID:
    return create_player(db, display_name="Host")


@pytest.fixture
def post(api: TestClient, db: Connection, host: UUID) -> int:
    response = create(api, host, court_id(db))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def route(post: int) -> str:
    return f"/posts/{post}/join-requests"


def send(api: TestClient, post: int, player: UUID, size=1, **fields):
    return api.post(route(post), headers=bearer(player), json={"group_size": size, **fields})


def decide(api: TestClient, post: int, request: int, host: UUID, decision="approve"):
    return api.post(
        route(post) + f"/{request}/decision", headers=bearer(host), json={"decision": decision}
    )


def own(api: TestClient, actor: UUID) -> list[dict]:
    response = api.get("/me/join-requests", headers=bearer(actor))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()["requests"]


def reviews(api: TestClient, post: int, actor: UUID) -> dict:
    response = api.get(route(post), headers=bearer(actor))
    assert response.status_code == 200, response.text
    return response.json()


def set_profile(db: Connection, owner: UUID, phone: str, skill: int) -> None:
    db.execute(
        text("update public.user_profiles set skill_level = :skill, phone = :phone where id = :id"),
        {"id": owner, "phone": phone, "skill": skill},
    )


def test_ac37_group_skill_message_private_and_pending_uses_no_places(api, db, host, post):
    player = create_player(db, display_name="Applicant")
    other = create_player(db)
    set_profile(db, player, "0951234567", 4)
    response = send(
        api, post, player, 2, group_skill_min=3, group_skill_max=4, message="We play doubles"
    )
    assert response.status_code == 201, response.text
    request = response.json()
    assert (request["status"], request["post"]["remaining"]) == ("pending", 2)
    assert (request["group_skill_min"], request["group_skill_max"]) == (3, 4)
    assert request["skill_snapshot"] == 4 and request["message"] == "We play doubles"
    assert own(api, player) == [request]
    assert own(api, other) == []
    assert reviews(api, post, host)["requests"] == [request]
    assert api.get(route(post), headers=bearer(other)).status_code == 403
    assert api.get(route(post)).status_code == 401
    assert api.get("/me/join-requests").status_code == 401
    public = api.get(f"/posts/{post}").text
    assert all(value not in public for value in ("We play doubles", "0951234567", "group_skill"))


@pytest.mark.parametrize(
    ("size", "fields"),
    [
        (0, {}),
        (3, {}),
        (1.5, {}),
        (True, {}),
        (2, {"group_skill_min": 2, "group_skill_max": 3}),
        (2, {"group_skill_min": 5, "group_skill_max": 4}),
        (2, {"group_skill_min": 3}),
        (1, {"group_skill_min": 3, "group_skill_max": 4}),
        (1, {"message": "x" * 201}),
    ],
)
def test_ac38_invalid_inputs_leave_no_request(api, db, host, post, size, fields):
    player = create_player(db)
    response = send(api, post, player, size, **fields)
    assert response.status_code == 422, response.text
    result = reviews(api, post, host)
    assert result["requests"] == [] and result["post"]["remaining"] == 2


def test_ac38_submission_boundaries_duplicates_and_reapplication(api, db, host, post):
    player = create_player(db)
    other = create_player(db)
    set_profile(db, player, "0951234567", 2)
    assert send(api, post, player).json()["error"]["fields"][0]["code"] == "join_skill_outside"
    assert send(api, post, host).status_code == 403
    set_profile(db, player, "0951234567", 5)
    first = send(api, post, player, 2, message="x" * 200)
    assert first.status_code == 201, first.text
    assert first.json()["group_skill_min"] == first.json()["group_skill_max"] == 5
    assert send(api, post, player, 2).json()["error"]["code"] == "join_request_exists"
    assert decide(api, post, first.json()["id"], host, "reject").json()["post"]["remaining"] == 2
    assert send(api, post, player).json()["error"]["code"] == "join_request_rejected"
    second = send(api, post, other, 1, message="")
    assert second.status_code == 201, second.text
    assert second.json()["group_skill_min"] == second.json()["group_skill_max"] == 3


def test_ac39_and_ac44_full_invalidates_other_requests_without_booking(api, db, host, post):
    players = [create_player(db) for _ in range(3)]
    requests = [
        send(api, post, player, size).json()
        for player, size in zip(players, (2, 1, 1), strict=True)
    ]
    approved = decide(api, post, requests[0]["id"], host)
    assert approved.status_code == 200, approved.text
    outcome = approved.json()
    assert outcome["status"] == "approved"
    assert outcome["post"]["recruitment_status"] == "full"
    assert outcome["post"]["approved_headcount"] == 2 and outcome["post"]["remaining"] == 0
    assert outcome["post"]["court_status"] == "held"
    for player in players[1:]:
        assert own(api, player)[0]["status"] == "invalid"
    assert decide(api, post, requests[0]["id"], host, "reject").json() == outcome
    assert decide(api, post, requests[1]["id"], host).json()["status"] == "invalid"
    linked = db.execute(
        text(
            "select b.claim_id from public.bookings b"
            " join public.recruitment_posts p on p.claim_id = b.claim_id where p.id = :id"
        ),
        {"id": post},
    )
    assert linked.first() is None


def test_ac42_contact_only_to_the_pair_until_start_including_closed(
    api, db, host, post, frozen_clock
):
    player = create_player(db)
    stranger = create_player(db)
    set_profile(db, host, "0951234567", 4)
    set_profile(db, player, "0957654321", 3)
    result = send(api, post, player)
    assert result.status_code == 201, result.text
    request = result.json()["id"]
    assert own(api, player)[0]["contact_phone"] is None
    assert reviews(api, post, host)["requests"][0]["contact_phone"] is None
    assert api.get(route(post), headers=bearer(stranger)).status_code == 403
    assert decide(api, post, request, stranger).status_code == 403
    assert decide(api, post, request, host).json()["contact_phone"] == "0957654321"
    assert own(api, stranger) == []
    set_profile(db, host, "0950011223", 4)

    for hour in (11, 13, 18, 19):
        frozen_clock.set(at(hour))
        assert reviews(api, post, host)["requests"][0]["contact_phone"] == (
            "0957654321" if hour < 19 else None
        )
        assert own(api, player)[0]["contact_phone"] == ("0950011223" if hour < 19 else None)
        for headers in ({}, bearer(host), bearer(player), bearer(stranger)):
            public = api.get(f"/posts/{post}", headers=headers).text
            assert "0950011223" not in public and "0957654321" not in public


def test_ac43_unfitting_group_stays_pending_and_expiry_persists_invalid(
    api, db, host, post, frozen_clock
):
    big, small = create_player(db), create_player(db)
    larger = send(api, post, big, 2).json()
    smaller = send(api, post, small).json()
    assert decide(api, post, smaller["id"], host).status_code == 200
    failed = decide(api, post, larger["id"], host)
    assert failed.status_code == 409 and failed.json()["error"]["code"] == "insufficient_places"
    assert own(api, big)[0]["status"] == "pending"
    assert own(api, big)[0]["post"]["approved_headcount"] == 1

    frozen_clock.set(at(13))
    assert own(api, big)[0]["status"] == "invalid"
    assert send(api, post, create_player(db)).json()["error"]["code"] == "recruitment_unavailable"
    assert decide(api, post, larger["id"], host).json()["status"] == "invalid"
    decided = db.execute(
        text("select decided_at from public.join_requests where id = :id"), {"id": larger["id"]}
    )
    assert decided.scalar_one() == at(13)


def test_br18_approval_updates_linked_booking_headcount_without_repricing(api, db, host, post):
    claim = db.execute(
        text("select claim_id from public.recruitment_posts where id = :id"), {"id": post}
    ).scalar_one()
    db.execute(
        text("update public.court_claims set kind = 'booking', expires_at = null where id = :id"),
        {"id": claim},
    )
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price)"
            " values (:id, 'web', 4, 300000)"
        ),
        {"id": claim},
    )
    applicant = create_player(db)
    request = send(api, post, applicant, 2).json()
    assert decide(api, post, request["id"], host).json()["status"] == "approved"
    booking = db.execute(
        text("select headcount, total_price from public.bookings where claim_id = :id"),
        {"id": claim},
    )
    assert booking.one() == (6, 300000)


def joins_on(connection: Connection) -> JoinRequestService:
    return JoinRequestService(
        SqlJoinRequestRepository(connection),
        SqlPostRepository(connection),
        SqlAccountRepository(connection),
        UnitOfWork(connection),
        AccessPolicy(),
        FrozenClock(race_at(10)),
    )


@pytest.fixture
def contenders(db_engine: Engine) -> Iterator[tuple[Actor, int, list[int]]]:
    with db_engine.begin() as connection:
        ids = [create_player(connection) for _ in range(3)]
        owner, first, second = [Actor(account, Role.PLAYER) for account in ids]
        result = service_on(connection).create_post(
            owner,
            court_id(connection),
            race_at(19),
            race_at(21),
            {**FIELDS, "additional_places": 1},
            [],
        )
        post_id, claim_id = result.post.id, result.post.claim.id
        requests = [
            joins_on(connection).submit(player, post_id, 1, None, None, None)[0].id
            for player in (first, second)
        ]
    try:
        yield owner, post_id, requests
    finally:
        with db_engine.begin() as connection:
            connection.execute(
                text("delete from public.join_requests where post_id = :id"), {"id": post_id}
            )
            connection.execute(
                text("delete from public.recruitment_posts where id = :id"), {"id": post_id}
            )
            connection.execute(
                text("delete from public.court_claims where id = :id"), {"id": claim_id}
            )
            connection.execute(
                text("delete from public.user_profiles where id = any(:ids)"), {"ids": ids}
            )
            connection.execute(text("delete from auth.users where id = any(:ids)"), {"ids": ids})


def test_ac40_two_transactions_compete_for_last_place(db_engine, contenders):
    host, post_id, (first, second) = contenders
    result = race(
        db_engine,
        lambda connection: joins_on(connection).decide(host, post_id, first, approve=True),
        lambda connection: joins_on(connection).decide(host, post_id, second, approve=True),
    )

    assert result.waited, result.trace
    assert result.outcome == "committed"
    with db_engine.begin() as connection:
        post, requests, _ = joins_on(connection).list_for_host(host, post_id)
        by_id = {request.id: request.status for request in requests}
        assert by_id == {first: JoinRequestStatus.APPROVED, second: JoinRequestStatus.INVALID}
        assert post.approved_headcount == 1 and post.remaining == 0
