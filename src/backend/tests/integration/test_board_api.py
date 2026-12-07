"""F07 recruitment board against PostgreSQL (UC-09; FR-36-FR-38; BR-13, BR-16, BR-19; AC-35,
AC-36; NFR-07, NFR-15).

Posts are created through the F06 API, so the board is checked against what F06 really writes.
The API runs on the test's own connection, rolled back afterwards. The server clock is frozen on
a day in the past, and posts committed by e2e runs or local use are removed inside the rolled-
back transaction, so "no filters" means exactly the posts of the test.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.core.clock import BUSINESS_TZ, FrozenClock
from app.repositories.database import get_connection
from tests.conftest import TEST_JWT_SECRET
from tests.integration.conftest import court_id, create_player

pytestmark = pytest.mark.db

D = "2025-07-15"  # date D of AC-35
NEXT_DAY = "2025-07-16"
PHONE = "0909000000"  # create_player's contact phone: must never appear on the board (BR-16)

# AC-35: post -> court, start hour, accepted levels. A and C are hosted by one player and B and
# D by another, as in TC-33, so nobody exceeds two valid holds (BR-09).
AC35 = {
    "A": ("Court 1", 18, (3, 5)),
    "B": ("Court 2", 20, (1, 3)),
    "C": ("Court 3", 19, (4, 5)),
    "D": ("Court 4", 17, (3, 4)),
}


def at(hour: int, minute: int = 0, second: int = 0, day: str = D) -> datetime:
    return datetime.fromisoformat(day).replace(
        hour=hour, minute=minute, second=second, tzinfo=BUSINESS_TZ
    )


def bearer(account_id: UUID) -> dict[str, str]:
    claims = {
        "sub": str(account_id),
        "aud": "authenticated",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, TEST_JWT_SECRET, algorithm='HS256')}"}


@pytest.fixture
def api(make_app, db: Connection, frozen_clock: FrozenClock) -> TestClient:
    for table in ("notifications", "join_requests", "recruitment_posts"):
        db.execute(text(f"delete from public.{table}"))  # noqa: S608 - rolled back
    frozen_clock.set(at(10))
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    return TestClient(app)


@pytest.fixture
def publish(api: TestClient, db: Connection) -> Callable[..., int]:
    """Create one post through POST /posts and return its id."""

    def _publish(
        host: UUID,
        court: str = "Court 1",
        hour: int = 18,
        skill: tuple[int, int] = (3, 5),
        title: str = "Doubles",
        day: str = D,
    ) -> int:
        response = api.post(
            "/posts",
            data={
                "court_id": court_id(db, court),
                "start": at(hour, day=day).isoformat(),
                "end": at(hour + 1, day=day).isoformat(),
                "title": title,
                "skill_min": skill[0],
                "skill_max": skill[1],
                "host_group_headcount": 2,
                "additional_places": 2,
            },
            headers=bearer(host),
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return _publish


@pytest.fixture
def ac35(db: Connection, publish: Callable[..., int]) -> dict[str, int]:
    first = create_player(db, display_name="Player A")
    second = create_player(db, display_name="Player B")
    hosts = {"A": first, "C": first, "B": second, "D": second}
    return {
        name: publish(hosts[name], court, hour, skill, title=name)
        for name, (court, hour, skill) in AC35.items()
    }


def titles(api: TestClient, **params: object) -> list[str]:
    response = api.get("/posts", params=params)
    assert response.status_code == 200, response.text
    return [post["title"] for post in response.json()]


def claim_of(db: Connection, post_id: int) -> int:
    return db.execute(
        text("select claim_id from public.recruitment_posts where id = :id"), {"id": post_id}
    ).scalar_one()


def secure_court(db: Connection, post_id: int) -> int:
    """What F09 will do: the hold becomes a confirmed booking on the same claim."""
    claim = claim_of(db, post_id)
    db.execute(
        text("update public.court_claims set kind = 'booking', expires_at = null where id = :id"),
        {"id": claim},
    )
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price, confirmed_at)"
            " values (:id, 'web', 2, 150000, :now)"
        ),
        {"id": claim, "now": at(10)},
    )
    return claim


# --- AC-35: filters and sorting -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"sort": "start", "order": "asc"}, ["D", "A", "C", "B"]),  # a, TC-78
        ({"sort": "start", "order": "desc"}, ["B", "C", "A", "D"]),  # b, TC-78
        ({"sort": "skill", "order": "asc"}, ["B", "D", "A", "C"]),  # c, TC-33
        ({"sort": "skill", "order": "desc"}, ["C", "D", "A", "B"]),  # d, TC-33
        ({"skill": 3, "date": D, "sort": "start", "order": "desc"}, ["B", "A", "D"]),  # e, TC-34
    ],
    ids=["a", "b", "c", "d", "e"],
)
def test_ac35_results_are_in_the_stated_order(
    api: TestClient, ac35: dict[str, int], params: dict[str, object], expected: list[str]
) -> None:
    assert titles(api, **params) == expected


def test_without_parameters_the_earliest_session_comes_first(
    api: TestClient, ac35: dict[str, int]
) -> None:
    assert titles(api) == ["D", "A", "C", "B"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        # FR-37 "the accepted range contains the selected level", both ends included.
        ({"skill": 1}, ["B"]),
        ({"skill": 4}, ["D", "A", "C"]),
        ({"skill": 5}, ["A", "C"]),
        ({"skill": 2}, ["B"]),
        # The start-time range includes both ends.
        ({"start_from": "19:00"}, ["C", "B"]),
        ({"start_from": "19:01"}, ["B"]),
        ({"start_to": "18:00"}, ["D", "A"]),
        ({"start_to": "17:59"}, ["D"]),
        ({"start_from": "18:00", "start_to": "19:00"}, ["A", "C"]),
        ({"start_from": "18:00", "start_to": "18:00"}, ["A"]),
        # Filters are combined with AND.
        ({"skill": 3, "start_from": "18:00", "start_to": "19:00"}, ["A"]),
        ({"skill": 1, "start_to": "19:00"}, []),
        ({"date": NEXT_DAY, "skill": 3}, []),
    ],
)
def test_each_filter_narrows_the_board(
    api: TestClient, ac35: dict[str, int], params: dict[str, object], expected: list[str]
) -> None:
    assert titles(api, **params) == expected


def test_the_date_and_the_start_time_are_read_in_the_venue_time_zone(
    api: TestClient, db: Connection, publish: Callable[..., int]
) -> None:
    host = create_player(db)
    # 05:00 on 16/07 in Ho Chi Minh City is still 15/07 in UTC.
    publish(host, hour=5, day=NEXT_DAY, title="Early")
    publish(host, hour=20, day=D, title="Late")

    assert titles(api, date=NEXT_DAY) == ["Early"]
    assert titles(api, date=D) == ["Late"]
    # Without a date, the time of day applies to every day.
    assert titles(api, start_to="06:00") == ["Early"]
    assert titles(api, start_from="19:00") == ["Late"]


@pytest.mark.parametrize("day", ["0001-01-01", "9999-12-31", "2020-01-01"])
def test_a_date_without_sessions_is_an_empty_board_not_an_error(
    api: TestClient, ac35: dict[str, int], day: str
) -> None:
    assert titles(api, date=day) == []


# --- AC-36 and BR-19: only posts accepting requests ----------------------------------------------


def test_ac36_full_closed_and_non_matching_posts_are_not_offered(
    api: TestClient, db: Connection, ac35: dict[str, int], frozen_clock: FrozenClock
) -> None:
    # TC-35. D: hold expired; A: full; C: court canceled; B: does not match the level.
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 2 where id = :id"),
        {"id": ac35["A"]},
    )
    canceled = secure_court(db, ac35["C"])
    db.execute(
        text("update public.court_claims set status = 'canceled' where id = :id"), {"id": canceled}
    )
    frozen_clock.set(at(11))  # D's deadline: 6 hours before its 17:00 start

    assert titles(api, date=D, skill=5) == []
    assert titles(api, date=D) == ["B"]


def test_a_hold_expires_at_read_time_without_any_write(
    api: TestClient, db: Connection, ac35: dict[str, int], frozen_clock: FrozenClock
) -> None:
    frozen_clock.set(at(10, 59, 59))
    assert titles(api) == ["D", "A", "C", "B"]
    frozen_clock.set(at(11))
    assert titles(api) == ["A", "C", "B"]

    # DG-02: the claim is not rewritten; only the server time decides.
    status = db.execute(
        text("select status from public.court_claims where id = :id"),
        {"id": claim_of(db, ac35["D"])},
    ).scalar_one()
    assert status == "active"


def test_a_secured_post_stays_until_play_starts(
    api: TestClient, db: Connection, ac35: dict[str, int], frozen_clock: FrozenClock
) -> None:
    secure_court(db, ac35["D"])  # 17:00
    frozen_clock.set(at(16, 59, 59))
    response = api.get("/posts").json()
    assert [(post["title"], post["court_status"]) for post in response] == [("D", "court_secured")]
    assert response[0]["hold_expires_at"] is None
    frozen_clock.set(at(17))
    assert titles(api) == []


# --- Access and privacy (BR-16, NFR-15) ----------------------------------------------------------


def test_the_board_is_public_and_shows_no_contact_data(
    api: TestClient, db: Connection, publish: Callable[..., int]
) -> None:
    host = create_player(db, display_name="Lan Anh")
    post_id = publish(host)

    response = api.get("/posts")
    assert response.status_code == 200
    (post,) = response.json()
    assert (post["id"], post["host"], post["is_host"]) == (
        post_id,
        {"display_name": "Lan Anh"},
        False,
    )
    assert (post["planned_total"], post["remaining"]) == (4, 2)
    assert (post["court_status"], post["recruitment_status"]) == ("held", "recruiting")
    assert PHONE not in response.text
    assert "@test.invalid" not in response.text
    assert str(host) not in response.text

    assert api.get("/posts", headers=bearer(host)).json()[0]["is_host"] is True


def test_an_invalid_token_is_not_read_as_a_guest(api: TestClient) -> None:
    response = api.get("/posts", headers={"Authorization": "Bearer not-a-token"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"skill": 0}, "skill"),
        ({"skill": 6}, "skill"),
        ({"skill": "good"}, "skill"),
        ({"date": "2025-13-01"}, "date"),
        ({"date": "tomorrow"}, "date"),
        ({"start_from": "25:00"}, "start_from"),
        ({"start_to": "6pm"}, "start_to"),
        ({"start_from": "19:00", "start_to": "18:00"}, "start_to"),
        ({"sort": "price"}, "sort"),
        ({"order": "up"}, "order"),
    ],
)
def test_an_invalid_parameter_is_a_field_error(
    api: TestClient, params: dict[str, object], field: str
) -> None:
    response = api.get("/posts", params=params)
    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "invalid_input"
    assert [item["field"] for item in error["fields"]] == [field]


def test_browsing_changes_no_post(api: TestClient, db: Connection, ac35: dict[str, int]) -> None:
    def snapshot() -> list[tuple]:
        rows = db.execute(
            text(
                "select p.*, c.kind, c.status, c.expires_at from public.recruitment_posts p"
                " join public.court_claims c on c.id = p.claim_id order by p.id"
            )
        )
        return [tuple(row) for row in rows]

    before = snapshot()
    titles(api, skill=3, date=D, sort="skill", order="desc")
    assert snapshot() == before
