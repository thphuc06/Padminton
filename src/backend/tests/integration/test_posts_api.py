"""F06 endpoints against PostgreSQL (UC-08, UC-18; FR-30-FR-35; BR-07, BR-09, BR-16-BR-19,
BR-22; AC-26-AC-34; NFR-03, NFR-11, NFR-15).

The API runs on the test's own connection, rolled back afterwards. The server clock is frozen on
a day in the past, so data committed on the same database by e2e runs or local use can never
overlap these intervals (the API never claims a past slot). Images go to an in-memory store,
except in the last test, which uses the local Supabase Storage.
"""

import logging
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.api.deps import get_image_store
from app.core.clock import BUSINESS_TZ, FrozenClock
from app.domain.recruitment import MAX_IMAGE_BYTES
from app.repositories.database import get_connection
from tests.conftest import TEST_JWT_SECRET
from tests.integration.conftest import court_id, create_player
from tests.unit.fakes import FakeImageStore

pytestmark = pytest.mark.db

DAY = "2025-06-10"
JPEG = b"\xff\xd8\xff\xe0" + b"j" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 64
GIF = b"GIF89a" + b"g" * 64
PHONE = "0909000000"  # create_player's contact phone: must never appear in a post (BR-16)


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2025, 6, 10, hour, minute, second, tzinfo=BUSINESS_TZ)


def iso(hour: int) -> str:
    return at(hour).isoformat()


def bearer(account_id: UUID) -> dict[str, str]:
    claims = {
        "sub": str(account_id),
        "aud": "authenticated",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, TEST_JWT_SECRET, algorithm='HS256')}"}


@pytest.fixture
def images() -> FakeImageStore:
    return FakeImageStore()


@pytest.fixture
def api(make_app, db: Connection, frozen_clock: FrozenClock, images: FakeImageStore) -> TestClient:
    frozen_clock.set(at(10))
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    app.dependency_overrides[get_image_store] = lambda: images
    return TestClient(app)


@pytest.fixture
def host(db: Connection) -> UUID:
    return create_player(db, display_name="Lan Anh")


def form(court: int, start: int = 19, end: int = 21, **fields: object) -> dict[str, object]:
    values: dict[str, object] = {
        "court_id": court,
        "start": iso(start),
        "end": iso(end),
        "title": "Friday doubles",
        "skill_min": 3,
        "skill_max": 5,
        "host_group_headcount": 4,
        "additional_places": 2,
    }
    values.update(fields)
    return {key: value for key, value in values.items() if value is not None}


def files(*contents: bytes) -> list[tuple[str, tuple[str, bytes, str]]]:
    return [("images", (f"photo{n}.bin", data, "image/jpeg")) for n, data in enumerate(contents)]


def create(api: TestClient, owner: UUID, court: int, *images_: bytes, **fields: object):
    return api.post(
        "/posts", data=form(court, **fields), files=files(*images_) or None, headers=bearer(owner)
    )


COUNTED = ("recruitment_posts", "court_claims")


def _rows(db: Connection, table: str) -> int:
    return db.execute(text(f"select count(*) from public.{table}")).scalar_one()  # noqa: S608


@pytest.fixture(autouse=True)
def _row_baseline(db: Connection) -> None:
    """Rows already in the database (e2e runs, local use) are not this test's: count from here."""
    db.info["row_baseline"] = {table: _rows(db, table) for table in COUNTED}


def count(db: Connection, table: str) -> int:
    """Rows this test added to `table` (its own transaction is rolled back afterwards)."""
    return _rows(db, table) - db.info["row_baseline"][table]


# --- UC-08 create -----------------------------------------------------------------------------


def test_ac26_a_player_creates_a_post_with_its_hold(
    api: TestClient, db: Connection, host: UUID, images: FakeImageStore
) -> None:
    # TC-77
    court = court_id(db, "Court 2")
    response = create(api, host, court, JPEG, PNG)
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["court"] == {"id": court, "name": "Court 2"}
    assert (body["start"], body["end"]) == (
        "2025-06-10T19:00:00+07:00",
        "2025-06-10T21:00:00+07:00",
    )
    assert body["hold_expires_at"] == "2025-06-10T13:00:00+07:00"  # min(+48 h, start - 6 h)
    assert (body["court_status"], body["recruitment_status"]) == ("held", "recruiting")
    assert (body["planned_total"], body["remaining"], body["approved_headcount"]) == (6, 2, 0)
    assert (body["host"], body["is_host"]) == ({"display_name": "Lan Anh"}, True)
    paths = [image["path"] for image in body["images"]]
    assert [image["position"] for image in body["images"]] == [1, 2]
    assert paths[0].startswith("posts/") and paths[0].endswith(".jpg")
    assert paths[1].startswith("posts/") and paths[1].endswith(".png")
    assert set(images.objects) == set(paths)

    claim = db.execute(
        text(
            "select c.kind, c.status, c.owner_id, c.expires_at, c.created_at"
            " from public.recruitment_posts p join public.court_claims c on c.id = p.claim_id"
            " where p.id = :id"
        ),
        {"id": body["id"]},
    ).one()
    assert (claim.kind, claim.status, claim.owner_id) == ("temporary_hold", "active", host)
    assert (claim.expires_at, claim.created_at) == (at(13), at(10))  # from the server clock

    # The public schedule (G-02) now shows the slots as held for a recruitment post.
    schedule = api.get("/schedule", params={"date": DAY, "court_id": court}).json()
    held = {
        datetime.fromisoformat(s["start"]).hour: (s["status"], s["held_kind"])
        for s in schedule["courts"][0]["slots"]
    }
    assert held[19] == held[20] == ("held", "recruitment_hold")
    assert held[21] == ("available", None)


def test_ac27c_n_and_r_follow_h_and_a(api: TestClient, db: Connection, host: UUID) -> None:
    # TC-28: h = 4, a = 5 (N = 9, r = 5)
    response = create(
        api, host, court_id(db, "Court 2"), host_group_headcount=4, additional_places=5
    )
    assert response.status_code == 201
    body = response.json()
    assert (body["planned_total"], body["remaining"], body["recruitment_status"]) == (
        9,
        5,
        "recruiting",
    )


def test_a_post_never_shows_contact_data(api: TestClient, db: Connection, host: UUID) -> None:
    # BR-16, NFR-15: only the host's display name is public.
    created = create(api, host, court_id(db, "Court 1"))
    email = db.execute(text("select email from auth.users where id = :id"), {"id": host}).scalar()
    public = api.get(f"/posts/{created.json()['id']}")
    for body in (created.text, public.text):
        assert PHONE not in body and email not in body and str(host) not in body


@pytest.mark.parametrize(
    ("headers", "status"),
    [({}, 401), ({"Authorization": "Bearer forged"}, 401)],
)
def test_guests_cannot_create_posts(
    api: TestClient, db: Connection, headers: dict[str, str], status: int
) -> None:
    # TC-09
    response = api.post("/posts", data=form(court_id(db, "Court 1")), headers=headers)
    assert response.status_code == status
    assert count(db, "recruitment_posts") == 0


def test_administrators_cannot_create_posts(api: TestClient, db: Connection, host: UUID) -> None:
    # TC-09
    db.execute(text("update public.user_profiles set role = 'admin' where id = :id"), {"id": host})
    response = create(api, host, court_id(db, "Court 1"))
    assert response.status_code == 403
    assert count(db, "court_claims") == 0


def test_ac27_every_invalid_field_is_reported_and_nothing_is_saved(
    api: TestClient, db: Connection, host: UUID
) -> None:
    # TC-27, TC-30, TC-37: every invalid field at once
    response = create(
        api,
        host,
        court_id(db, "Court 1"),
        title="",
        description="d" * 501,
        skill_min=5,
        skill_max=3,
        additional_places=0,
    )
    assert response.status_code == 422
    codes = {f["field"]: f["code"] for f in response.json()["error"]["fields"]}
    assert codes == {
        "title": "required",
        "description": "too_long",
        "skill_min": "above_skill_max",
        "additional_places": "out_of_range",
    }
    assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (0, 0)


def error_fields(response: httpx.Response) -> list[tuple[str, str]]:
    return [(f["field"], f["code"]) for f in response.json()["error"]["fields"]]


def stored_description(db: Connection, post_id: int) -> str | None:
    return db.execute(
        text("select description from public.recruitment_posts where id = :id"), {"id": post_id}
    ).scalar_one()


# A browser sends a textarea line break as CR LF in multipart/form-data.
DESCRIPTION_500 = "d" * 250 + "\r\n" + "d" * 249  # 500 characters: the line break counts once
STORED_500 = "d" * 250 + "\n" + "d" * 249


def test_a_500_character_description_with_a_line_break_is_accepted(
    api: TestClient, db: Connection, host: UUID
) -> None:
    # TC-28 (FR-30): stored with LF, so varchar(500) holds every accepted description.
    response = create(api, host, court_id(db, "Court 1"), description=DESCRIPTION_500)
    assert response.status_code == 201, response.text
    assert response.json()["description"] == STORED_500
    assert stored_description(db, response.json()["id"]) == STORED_500


def test_a_501_character_description_with_a_line_break_is_rejected(
    api: TestClient, db: Connection, host: UUID
) -> None:
    # TC-27 (FR-30, AC-27g)
    response = create(api, host, court_id(db, "Court 1"), description=DESCRIPTION_500 + "d")
    assert response.status_code == 422
    assert error_fields(response) == [("description", "too_long")]
    assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (0, 0)


@pytest.mark.parametrize(("h", "status"), [(32_766, 201), (32_767, 422)])
def test_n_must_fit_the_booking_headcount_when_a_post_is_created(
    api: TestClient, db: Connection, host: UUID, h: int, status: int
) -> None:
    # N = h + a at most 32,767: a linked booking stores h + q (q <= a) in a smallint (BR-18).
    response = create(
        api, host, court_id(db, "Court 1"), host_group_headcount=h, additional_places=1
    )
    assert response.status_code == status, response.text
    if status == 422:
        assert error_fields(response) == [("additional_places", "total_out_of_range")]
        assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (0, 0)
    else:
        assert response.json()["planned_total"] == 32_767


@pytest.mark.parametrize(
    ("overrides", "field", "code"),
    [
        ({"court_id": 999_999}, "court_id", "not_found"),
        ({"start": "2025-06-10T19:00:00"}, "start", "timezone_aware"),
        ({"court_id": "abc"}, "court_id", "int_parsing"),
        ({"skill_min": "3.5"}, "skill_min", "int_parsing"),
        ({"role": "admin"}, "role", "extra_forbidden"),
        # PostgreSQL cannot store NUL: refused as input, never a 500.
        ({"title": "Friday\x00doubles"}, "title", "invalid_characters"),
    ],
)
def test_malformed_requests_are_rejected(
    api: TestClient, db: Connection, host: UUID, overrides: dict, field: str, code: str
) -> None:
    data = {**form(court_id(db, "Court 1")), **overrides}
    response = api.post("/posts", data=data, headers=bearer(host))
    assert response.status_code == 422
    assert (field, code) in {(f["field"], f["code"]) for f in response.json()["error"]["fields"]}
    assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (0, 0)


def test_a_body_that_is_not_form_data_is_rejected(
    api: TestClient, db: Connection, host: UUID
) -> None:
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    refused = {
        "field": "body",
        "code": "form_data_required",
        "message": "Send the post as multipart/form-data.",
    }
    # Without this check, JSON would be read as an empty form: the edit would "succeed".
    for response in (
        api.post("/posts", json=form(court_id(db, "Court 2")), headers=bearer(host)),
        api.patch(f"/posts/{post_id}", json={"title": "Changed"}, headers=bearer(host)),
    ):
        assert response.status_code == 422
        assert response.json()["error"]["fields"] == [refused]
    assert api.get(f"/posts/{post_id}").json()["title"] == "Friday doubles"
    assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (1, 1)
    # The token is checked first: a guest gets 401 whatever the body is.
    assert api.post("/posts", json=form(court_id(db, "Court 2"))).status_code == 401
    assert api.patch(f"/posts/{post_id}", json={"title": "Changed"}).status_code == 401


@pytest.mark.parametrize(
    ("now", "status"),
    [(at(12, 30), 201), (at(12, 30, 1), 422)],  # AC-27a, AC-27b
)
def test_ac27_the_hold_window_boundary(
    api: TestClient,
    db: Connection,
    host: UUID,
    frozen_clock: FrozenClock,
    now: datetime,
    status: int,
) -> None:
    # TC-05
    frozen_clock.set(now)
    response = create(api, host, court_id(db, "Court 3"), start=19, end=20)
    assert response.status_code == status
    if status == 422:
        assert response.json()["error"]["fields"][0]["code"] == "hold_window_too_short"


def test_ac28_an_occupied_interval_returns_409(api: TestClient, db: Connection, host: UUID) -> None:
    other = create_player(db)
    court = court_id(db, "Court 2")
    assert create(api, other, court).status_code == 201
    response = create(api, host, court, PNG, start=20, end=21)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "interval_taken"
    assert count(db, "recruitment_posts") == 1


def test_ac30_a_third_valid_hold_is_rejected(api: TestClient, db: Connection, host: UUID) -> None:
    # TC-55
    for name in ("Court 1", "Court 2"):
        assert create(api, host, court_id(db, name)).status_code == 201
    response = create(api, host, court_id(db, "Court 3"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "hold_limit_reached"
    assert count(db, "court_claims") == 2


# --- NFR-03 images ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("contents", "status", "code"),
    [
        ((GIF,), 415, "unsupported_image_type"),
        ((b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"w" * 64,), 415, "unsupported_image_type"),
        ((b"%PDF-1.7\n" + b"d" * 64,), 415, "unsupported_image_type"),
        ((JPEG, GIF), 415, "unsupported_image_type"),  # one bad file rejects the whole post
        ((JPEG + b"x" * (MAX_IMAGE_BYTES + 1 - len(JPEG)),), 413, "image_too_large"),
        ((PNG, PNG, PNG, PNG), 422, "invalid_input"),
    ],
)
def test_nfr03_invalid_images_are_rejected_before_storage(
    api: TestClient,
    db: Connection,
    host: UUID,
    images: FakeImageStore,
    contents: tuple[bytes, ...],
    status: int,
    code: str,
) -> None:
    # TC-11, TC-12
    response = create(api, host, court_id(db, "Court 1"), *contents)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert images.upload_calls == 0
    assert (count(db, "recruitment_posts"), count(db, "court_claims")) == (0, 0)


@pytest.mark.parametrize("size", [MAX_IMAGE_BYTES - 1, MAX_IMAGE_BYTES])  # 5,242,879 and 5 MB
def test_nfr03_images_up_to_5_mb_are_accepted(
    api: TestClient, db: Connection, host: UUID, images: FakeImageStore, size: int
) -> None:
    # TC-11
    image = PNG + b"x" * (size - len(PNG))
    response = create(api, host, court_id(db, "Court 1"), image)
    assert response.status_code == 201
    [(stored, content_type)] = images.objects.values()
    assert (stored, content_type) == (image, "image/png")
    stored_size = db.execute(
        text("select size_bytes from public.post_images where post_id = :post"),
        {"post": response.json()["id"]},
    ).scalar_one()
    assert stored_size == size


def test_nfr03_a_fourth_image_is_rejected_before_storage(
    api: TestClient, db: Connection, host: UUID, images: FakeImageStore
) -> None:
    # TC-12
    created = create(api, host, court_id(db, "Court 1"), JPEG, PNG, JPEG).json()
    uploads = images.upload_calls
    response = edit(api, host, created["id"], PNG, title="Four images")
    assert response.status_code == 422
    assert [(f["field"], f["code"]) for f in response.json()["error"]["fields"]] == [
        ("images", "too_many")
    ]
    assert images.upload_calls == uploads  # nothing reached the storage
    assert api.get(f"/posts/{created['id']}").json() == {**created, "is_host": False}


# --- Reading ----------------------------------------------------------------------------------


def test_guests_hosts_and_other_players_read_a_post(
    api: TestClient, db: Connection, host: UUID
) -> None:
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    other = create_player(db)
    assert api.get(f"/posts/{post_id}").json()["is_host"] is False
    assert api.get(f"/posts/{post_id}", headers=bearer(other)).json()["is_host"] is False
    assert api.get(f"/posts/{post_id}", headers=bearer(host)).json()["is_host"] is True
    assert api.get(f"/posts/{post_id}", headers={"Authorization": "Bearer x"}).status_code == 401
    assert api.get("/posts/999999").status_code == 404
    assert api.get("/posts/0").status_code == 422


def test_ac29_the_post_closes_at_the_hold_deadline(
    api: TestClient, db: Connection, host: UUID, frozen_clock: FrozenClock
) -> None:
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    frozen_clock.set(at(13))
    body = api.get(f"/posts/{post_id}").json()
    assert (body["court_status"], body["recruitment_status"]) == ("hold_expired", "closed")
    stored = db.execute(
        text(
            "select c.status from public.court_claims c"
            " join public.recruitment_posts p on p.claim_id = c.id where p.id = :post"
        ),
        {"post": post_id},
    ).scalar_one()
    assert stored == "active"  # derived on read; nothing was rewritten (ADR-004)


def test_hosts_list_their_own_posts(api: TestClient, db: Connection, host: UUID) -> None:
    create(api, host, court_id(db, "Court 1"), start=17, end=18)
    create(api, host, court_id(db, "Court 2"))
    create(api, create_player(db), court_id(db, "Court 3"))
    listed = api.get("/me/posts", headers=bearer(host)).json()
    assert [(p["court"]["name"], p["is_host"]) for p in listed] == [
        ("Court 2", True),
        ("Court 1", True),
    ]
    assert api.get("/me/posts").status_code == 401


def test_the_hold_preview_shows_the_server_deadline_and_price(
    api: TestClient, db: Connection, host: UUID
) -> None:
    court = court_id(db, "Court 2")
    params = {"court_id": court, "start": iso(19), "end": iso(21)}
    preview = api.get("/holds/preview", params=params, headers=bearer(host))
    assert preview.status_code == 200, preview.text
    assert preview.json() == {
        "court_id": court,
        "start": "2025-06-10T19:00:00+07:00",
        "end": "2025-06-10T21:00:00+07:00",
        "expires_at": "2025-06-10T13:00:00+07:00",
        "total_price": 300000,
        "valid_holds": 0,
        "hold_limit": 2,
    }
    assert count(db, "court_claims") == 0
    too_late = {**params, "start": iso(16), "end": iso(17)}
    assert api.get("/holds/preview", params=too_late, headers=bearer(host)).status_code == 422
    assert api.get("/holds/preview", params=params).status_code == 401


# --- UC-18 edit -------------------------------------------------------------------------------


def edit(api: TestClient, owner: UUID, post_id: int, *images_: bytes, **fields: object):
    data = {key: value for key, value in fields.items() if key != "remove_image_ids"}
    if "remove_image_ids" in fields:
        data["remove_image_ids"] = fields["remove_image_ids"]
    return api.patch(
        f"/posts/{post_id}", data=data, files=files(*images_) or None, headers=bearer(owner)
    )


def test_ac31_the_host_adds_places_and_replaces_the_image(
    api: TestClient,
    db: Connection,
    host: UUID,
    images: FakeImageStore,
    frozen_clock: FrozenClock,
) -> None:
    # TC-88
    created = create(api, host, court_id(db, "Court 1"), JPEG).json()
    old = created["images"][0]
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 1 where id = :id"),
        {"id": created["id"]},
    )
    frozen_clock.set(at(11))

    response = edit(
        api, host, created["id"], PNG, additional_places=3, remove_image_ids=[old["id"]]
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["planned_total"], body["remaining"], body["approved_headcount"]) == (7, 2, 1)
    assert [i["position"] for i in body["images"]] == [1]
    assert body["images"][0]["path"].endswith(".png")
    assert body["hold_expires_at"] == created["hold_expires_at"]  # AC-30: deadline unchanged
    assert body["updated_at"] == "2025-06-10T11:00:00+07:00"
    # The removed object is deleted after the response (BackgroundTasks run after commit).
    assert old["path"] in images.deleted and old["path"] not in images.objects


def test_an_edit_clears_the_description(api: TestClient, db: Connection, host: UUID) -> None:
    post_id = create(
        api, host, court_id(db, "Court 1"), description="Doubles, rotate partners."
    ).json()["id"]
    response = edit(api, host, post_id, description="")
    assert response.status_code == 200
    assert response.json()["description"] is None


@pytest.mark.parametrize(("extra", "status"), [("", 200), ("d", 422)])
def test_an_edit_counts_a_line_break_in_the_description_once(
    api: TestClient, db: Connection, host: UUID, extra: str, status: int
) -> None:
    post_id = create(api, host, court_id(db, "Court 1"), description="Short.").json()["id"]
    response = edit(api, host, post_id, description=DESCRIPTION_500 + extra)
    assert response.status_code == status, response.text
    if status == 200:
        assert stored_description(db, post_id) == STORED_500
    else:
        assert error_fields(response) == [("description", "too_long")]
        assert stored_description(db, post_id) == "Short."


@pytest.mark.parametrize(("a", "status"), [(32_763, 200), (32_764, 422)])
def test_n_must_fit_the_booking_headcount_when_a_post_is_edited(
    api: TestClient, db: Connection, host: UUID, a: int, status: int
) -> None:
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]  # h = 4
    response = edit(api, host, post_id, additional_places=a)
    assert response.status_code == status, response.text
    if status == 422:
        assert error_fields(response) == [("additional_places", "total_out_of_range")]
        assert api.get(f"/posts/{post_id}").json()["additional_places"] == 2
    else:
        assert response.json()["planned_total"] == 32_767


def test_an_empty_title_or_number_sent_in_an_edit_is_an_error(
    api: TestClient, db: Connection, host: UUID
) -> None:
    # A field sent empty counts as sent (FastAPI alone would ignore it and change nothing).
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    response = edit(api, host, post_id, title="", additional_places="")
    assert response.status_code == 422
    codes = {f["field"]: f["code"] for f in response.json()["error"]["fields"]}
    assert codes == {"title": "required", "additional_places": "required"}
    assert api.get(f"/posts/{post_id}").json()["title"] == "Friday doubles"


@pytest.mark.parametrize("field", ["court_id", "start", "end"])
def test_ac32_the_court_and_time_cannot_be_edited(
    api: TestClient, db: Connection, host: UUID, field: str
) -> None:
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    value = {"court_id": court_id(db, "Court 2"), "start": iso(17), "end": iso(18)}[field]
    response = edit(api, host, post_id, **{field: value})
    assert response.status_code == 422
    assert response.json()["error"]["fields"][0] == {
        "field": field,
        "code": "extra_forbidden",
        "message": "Extra inputs are not permitted",
    }


def test_ac32_only_the_host_can_edit(api: TestClient, db: Connection, host: UUID) -> None:
    # TC-09
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    other = create_player(db)
    assert edit(api, other, post_id, title="Mine now").status_code == 403
    assert api.patch(f"/posts/{post_id}", data={"title": "x"}).status_code == 401
    assert edit(api, host, 999_999, title="x").status_code == 404
    assert api.get(f"/posts/{post_id}").json()["title"] == "Friday doubles"


def test_ac32_a_closed_post_cannot_be_edited(
    api: TestClient, db: Connection, host: UUID, frozen_clock: FrozenClock
) -> None:
    # TC-56
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    frozen_clock.set(at(13))  # the hold expired: the post is Closed
    response = edit(api, host, post_id, additional_places=3)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "post_not_editable"


TOO_LARGE = JPEG + b"x" * (MAX_IMAGE_BYTES + 1 - len(JPEG))


@pytest.mark.parametrize(
    ("fields", "new_images", "status", "error"),
    [
        ({"additional_places": 1}, (), 422, ("additional_places", "below_approved")),  # a < q
        ({"host_group_headcount": 0}, (), 422, ("host_group_headcount", "out_of_range")),
        ({"title": "Changed"}, (GIF,), 415, "unsupported_image_type"),
        ({"title": "Changed"}, (PNG, TOO_LARGE), 413, "image_too_large"),
    ],
)
def test_ac32_an_invalid_edit_changes_nothing(
    api: TestClient,
    db: Connection,
    host: UUID,
    images: FakeImageStore,
    frozen_clock: FrozenClock,
    fields: dict[str, object],
    new_images: tuple[bytes, ...],
    status: int,
    error: tuple[str, str] | str,
) -> None:
    # TC-56
    created = create(api, host, court_id(db, "Court 1"), JPEG, additional_places=3).json()
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 2 where id = :id"),
        {"id": created["id"]},
    )
    before = api.get(f"/posts/{created['id']}", headers=bearer(host)).json()
    uploads = images.upload_calls
    frozen_clock.set(at(11))

    response = edit(
        api,
        host,
        created["id"],
        *new_images,
        remove_image_ids=[created["images"][0]["id"]],
        **fields,
    )

    assert response.status_code == status
    body = response.json()["error"]
    if isinstance(error, tuple):
        assert [(f["field"], f["code"]) for f in body["fields"]] == [error]
    else:
        assert body["code"] == error
    # AC-32: nothing is saved, the image stays, q and the hold deadline are unchanged.
    assert api.get(f"/posts/{created['id']}", headers=bearer(host)).json() == before
    assert images.upload_calls == uploads and images.deleted == []


def test_a_failed_storage_delete_after_an_edit_is_logged(
    api: TestClient,
    db: Connection,
    host: UUID,
    images: FakeImageStore,
    caplog: pytest.LogCaptureFixture,
) -> None:
    created = create(api, host, court_id(db, "Court 1"), JPEG).json()
    [image] = created["images"]
    images.fail_delete = True
    with caplog.at_level(logging.WARNING):
        response = edit(api, host, created["id"], remove_image_ids=[image["id"]])
    # The edit is committed; only the object stays in the bucket, named in the log.
    assert response.status_code == 200 and response.json()["images"] == []
    assert image["path"] in images.objects
    assert f"from storage: ['{image['path']}']" in caplog.text


def add_request(
    db: Connection, post_id: int, status: str, skill: int, group: tuple[int, int], size: int = 1
) -> int:
    return db.execute(
        text(
            "insert into public.join_requests (post_id, requester_id, group_size,"
            " skill_snapshot, group_skill_min, group_skill_max, status, decided_at)"
            " values (:post, :requester, :size, :skill, :low, :high, :status, :decided_at)"
            " returning id"
        ),
        {
            "post": post_id,
            "requester": create_player(db),
            "size": size,
            "skill": skill,
            "low": group[0],
            "high": group[1],
            "status": status,
            # chk_request_decision_time: decided_at is set exactly when no longer Pending.
            "decided_at": None if status == "pending" else at(10),
        },
    ).scalar_one()


def request_status(db: Connection, request_id: int) -> tuple[str, datetime | None]:
    row = db.execute(
        text("select status, decided_at from public.join_requests where id = :id"),
        {"id": request_id},
    ).one()
    return row.status, row.decided_at


def test_ac33_a_narrower_range_invalidates_pending_requests_outside_it(
    api: TestClient, db: Connection, host: UUID, frozen_clock: FrozenClock
) -> None:
    # TC-57
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]  # [3, 5]
    approved = add_request(db, post_id, "approved", 3, (3, 3))
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 1 where id = :id"),
        {"id": post_id},
    )
    outside = add_request(db, post_id, "pending", 3, (3, 3))
    group_outside = add_request(db, post_id, "pending", 4, (3, 4), size=2)
    inside = add_request(db, post_id, "pending", 4, (4, 5), size=2)
    frozen_clock.set(at(11))

    response = edit(api, host, post_id, skill_min=4)

    assert response.status_code == 200, response.text
    assert response.json()["approved_headcount"] == 1  # q does not decrease
    assert request_status(db, approved)[0] == "approved"
    assert request_status(db, outside) == ("invalid", at(11))
    assert request_status(db, group_outside)[0] == "invalid"
    assert request_status(db, inside) == ("pending", None)


def test_ac34_a_full_post_reopens_without_restoring_invalid_requests(
    api: TestClient, db: Connection, host: UUID
) -> None:
    # TC-88 (AC-34)
    post_id = create(api, host, court_id(db, "Court 1")).json()["id"]
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 2 where id = :id"),
        {"id": post_id},
    )
    invalid = add_request(db, post_id, "invalid", 3, (3, 3))
    assert api.get(f"/posts/{post_id}").json()["recruitment_status"] == "full"

    body = edit(api, host, post_id, additional_places=3).json()
    assert (body["recruitment_status"], body["remaining"]) == ("recruiting", 1)
    assert request_status(db, invalid)[0] == "invalid"


def test_fr46_an_edit_that_fills_the_post_invalidates_pending_requests(
    api: TestClient, db: Connection, host: UUID
) -> None:
    post_id = create(api, host, court_id(db, "Court 1"), additional_places=3).json()["id"]
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 2 where id = :id"),
        {"id": post_id},
    )
    pending = add_request(db, post_id, "pending", 3, (3, 3))
    body = edit(api, host, post_id, additional_places=2).json()
    assert body["recruitment_status"] == "full"
    assert request_status(db, pending)[0] == "invalid"


def test_br18_a_linked_booking_headcount_grows_with_h_plus_q(
    api: TestClient, db: Connection, host: UUID
) -> None:
    created = create(api, host, court_id(db, "Court 1"), additional_places=3).json()
    claim_id = db.execute(
        text("select claim_id from public.recruitment_posts where id = :id"), {"id": created["id"]}
    ).scalar_one()
    # The state F09 leaves behind: the hold became the linked booking for h + q = 6 people.
    db.execute(
        text("update public.court_claims set kind = 'booking', expires_at = null where id = :id"),
        {"id": claim_id},
    )
    db.execute(
        text(
            "insert into public.bookings (claim_id, source, headcount, total_price)"
            " values (:id, 'web', 6, 300000)"
        ),
        {"id": claim_id},
    )
    db.execute(
        text("update public.recruitment_posts set approved_headcount = 2 where id = :id"),
        {"id": created["id"]},
    )

    body = edit(api, host, created["id"], host_group_headcount=6).json()

    assert body["court_status"] == "court_secured" and body["hold_expires_at"] is None
    headcount, price = db.execute(
        text("select headcount, total_price from public.bookings where claim_id = :id"),
        {"id": claim_id},
    ).one()
    assert (headcount, price) == (8, 300000)  # p = max(6, h + q); the price never changes


# --- Real Supabase Storage (NFR-03: no rejected file remains in the bucket) ------------------


@pytest.fixture
def storage_api(make_app, db: Connection, frozen_clock: FrozenClock) -> Iterator[TestClient]:
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not (url and key):
        pytest.fail("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for this test")
    frozen_clock.set(at(10))
    app = make_app("local", supabase_url=url, supabase_service_role_key=key)
    app.dependency_overrides[get_connection] = lambda: db
    yield TestClient(app)


def stored_objects() -> set[str]:
    url, key = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    response = httpx.post(
        f"{url}/storage/v1/object/list/post-images",
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
        json={"prefix": "posts/", "limit": 1000, "offset": 0},
        timeout=15,
    )
    response.raise_for_status()
    return {f"posts/{entry['name']}" for entry in response.json()}


def public_status(path: str) -> int:
    url = os.environ["SUPABASE_URL"].rstrip("/")
    return httpx.get(f"{url}/storage/v1/object/public/post-images/{path}", timeout=15).status_code


def test_images_go_to_supabase_storage_and_rejected_files_never_do(
    storage_api: TestClient, db: Connection, host: UUID
) -> None:
    # TC-12: no rejected file remains in storage
    before = stored_objects()
    court = court_id(db, "Court 4")
    try:
        # NFR-03: a file of another type or over 5 MB is never written, not even its siblings.
        assert create(storage_api, host, court, PNG, GIF).status_code == 415
        assert create(storage_api, host, court, PNG, TOO_LARGE).status_code == 413
        assert stored_objects() == before

        created = create(storage_api, host, court, PNG, JPEG, PNG)
        assert created.status_code == 201, created.text
        post_id, images_ = created.json()["id"], created.json()["images"]
        paths = {image["path"] for image in images_}
        assert stored_objects() == before | paths
        assert public_status(images_[0]["path"]) == 200  # the bucket is publicly readable

        # NFR-03: a fourth image for a post that has three is rejected before storage.
        assert edit(storage_api, host, post_id, JPEG).status_code == 422
        assert stored_objects() == before | paths

        # Replacing an image stores the new object and deletes the old one after the commit.
        replaced = edit(storage_api, host, post_id, JPEG, remove_image_ids=[images_[1]["id"]])
        assert replaced.status_code == 200, replaced.text
        now_stored = {image["path"] for image in replaced.json()["images"]}
        assert len(now_stored) == 3 and images_[1]["path"] not in now_stored
        assert stored_objects() == before | now_stored
    finally:
        # The database rows roll back with the test; storage objects do not.
        leftovers = stored_objects() - before
        if leftovers:
            url = os.environ["SUPABASE_URL"].rstrip("/")
            key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
            httpx.request(
                "DELETE",
                f"{url}/storage/v1/object/post-images",
                headers={"apikey": key, "Authorization": f"Bearer {key}"},
                json={"prefixes": sorted(leftovers)},
                timeout=15,
            )
