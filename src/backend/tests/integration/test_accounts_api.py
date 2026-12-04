"""F01 against the local Supabase stack: real Auth Admin API, trigger, JWT and database.

Covers AC-01, AC-02a, AC-03 (log-in yields a session whose role comes from the profile),
AC-51, AC-52 and the NFR-11 role-escalation check of TC-10. Users created here are committed
by Supabase Auth, so they cannot be rolled back; every test deletes its users afterwards.
"""

import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.clock import FrozenClock, get_clock
from app.core.config import Settings
from app.main import create_app

pytestmark = pytest.mark.db

PASSWORD = "caulong1"  # AC-01: exactly 8 characters with letters and digits


@pytest.fixture
def api(db_engine: Engine, frozen_clock: FrozenClock) -> Iterator[TestClient]:
    """The real application, configured from the environment like the deployed API."""
    for name in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ANON_KEY"):
        if not os.environ.get(name):
            pytest.fail(f"{name} is required for the accounts API tests")
    app = create_app(Settings(_env_file=None))  # type: ignore[call-arg]
    app.dependency_overrides[get_clock] = lambda: frozen_clock
    with TestClient(app) as client:
        yield client
    app.state.engine.dispose()


@pytest.fixture
def new_email(db_engine: Engine) -> Iterator[Callable[[], str]]:
    """Unique e-mail addresses; the matching users are deleted after the test."""
    emails: list[str] = []

    def make() -> str:
        emails.append(f"f01-{uuid4().hex[:12]}@test.invalid")
        return emails[-1]

    yield make
    with db_engine.begin() as connection:
        connection.execute(
            text(
                "delete from public.user_profiles"
                " where id in (select id from auth.users where email = any(:emails))"
            ),
            {"emails": emails},
        )
        connection.execute(
            text("delete from auth.users where email = any(:emails)"), {"emails": emails}
        )


def register(api: TestClient, email: str, **overrides: object) -> httpx.Response:
    body = {
        "email": email,
        "password": PASSWORD,
        "display_name": "Lan Anh",
        "phone": "0901 234 567",
        "skill_level": 3,
        **overrides,
    }
    return api.post("/auth/register", json=body)


def log_in(email: str, password: str = PASSWORD) -> httpx.Response:
    """UC-02 as the web client does it: directly with Supabase Auth, using the anon key."""
    url = os.environ["SUPABASE_URL"].rstrip("/")
    return httpx.post(
        f"{url}/auth/v1/token?grant_type=password",
        headers={"apikey": os.environ["SUPABASE_ANON_KEY"]},
        json={"email": email, "password": password},
        timeout=15,
    )


def bearer(account_id: UUID) -> dict[str, str]:
    """A token signed like the local stack's legacy HS256 tokens (no log-in rate limit)."""
    secret = os.environ.get("SUPABASE_JWT_SECRET", "")
    if not secret:
        pytest.fail("SUPABASE_JWT_SECRET is required for the accounts API tests")
    claims = {
        "sub": str(account_id),
        "aud": "authenticated",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return {"Authorization": f"Bearer {jwt.encode(claims, secret, algorithm='HS256')}"}


def profile_row(db_engine: Engine, account_id: str) -> dict:
    with db_engine.connect() as connection:
        row = connection.execute(
            text(
                "select role, phone, skill_level, updated_at"
                " from public.user_profiles where id = :id"
            ),
            {"id": account_id},
        ).one()
    return row._asdict()


def count_users(db_engine: Engine, email: str) -> int:
    with db_engine.connect() as connection:
        return connection.execute(
            text("select count(*) from auth.users where email = :e"), {"e": email}
        ).scalar_one()


def test_registered_player_can_log_in_and_read_the_profile(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # AC-01, AC-03
    email = new_email()
    created = register(api, email.upper())  # e-mail addresses are case-insensitive
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["email"] == email
    assert (body["role"], body["skill_level"], body["display_name"]) == ("player", 3, "Lan Anh")
    assert body["phone"] == "0901 234 567"
    assert "password" not in created.text.lower()  # NFR-10: nothing about the password

    session = log_in(email)
    assert session.status_code == 200
    me = api.get("/me", headers={"Authorization": f"Bearer {session.json()['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == body["id"]
    assert me.json()["role"] == "player"
    assert profile_row(db_engine, body["id"])["role"] == "player"


def test_wrong_password_creates_no_session(api: TestClient, new_email: Callable[[], str]) -> None:
    # AC-04a: Supabase Auth refuses the log-in; the client shows one generic message.
    email = new_email()
    assert register(api, email).status_code == 201
    assert log_in(email, "wrong-pass-123").status_code == 400


def test_registration_cannot_choose_a_role(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # FR-01: public registration never grants administrator privileges.
    email = new_email()
    response = register(api, email, role="admin")
    assert response.status_code == 422
    assert [f["field"] for f in response.json()["error"]["fields"]] == ["role"]
    assert count_users(db_engine, email) == 0


def test_email_in_use_is_a_field_error_and_creates_nothing(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # AC-02a
    email = new_email()
    assert register(api, email).status_code == 201
    again = register(api, email, display_name="Someone Else")
    assert again.status_code == 422
    assert again.json()["error"]["fields"] == [
        {"field": "email", "code": "email_taken", "message": "This email is already in use."}
    ]
    assert count_users(db_engine, email) == 1


def test_invalid_form_reports_every_field_and_creates_nothing(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # AC-02b-g in one submission: no account, an error beside each field.
    email = new_email()
    response = register(
        api, email, password="cau1234", display_name="n" * 51, phone="", skill_level=None
    )
    assert response.status_code == 422
    codes = {f["field"]: f["code"] for f in response.json()["error"]["fields"]}
    assert codes == {
        "password": "too_short",
        "display_name": "too_long",
        "phone": "required",
        "skill_level": "required",
    }
    assert count_users(db_engine, email) == 0


def test_player_updates_phone_and_skill(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine, frozen_clock: FrozenClock
) -> None:
    # AC-51; updated_at is written from the server Clock (test conventions).
    account_id = register(api, new_email()).json()["id"]
    response = api.patch(
        "/me/profile",
        json={"phone": "0988 777 666", "skill_level": 1},
        headers=bearer(UUID(account_id)),
    )
    assert response.status_code == 200
    assert (response.json()["phone"], response.json()["skill_level"]) == ("0988 777 666", 1)
    row = profile_row(db_engine, account_id)
    assert (row["phone"], row["skill_level"]) == ("0988 777 666", 1)
    assert row["updated_at"] == frozen_clock.now()


def test_empty_phone_is_rejected_and_nothing_changes(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # AC-52
    account_id = register(api, new_email()).json()["id"]
    response = api.patch(
        "/me/profile", json={"phone": "  ", "skill_level": 5}, headers=bearer(UUID(account_id))
    )
    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["field"] == "phone"
    row = profile_row(db_engine, account_id)
    assert (row["phone"], row["skill_level"], row["updated_at"]) == ("0901 234 567", 3, None)


def test_role_cannot_be_changed_through_the_profile(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # TC-10 / NFR-11: a player cannot escalate to administrator.
    account_id = register(api, new_email()).json()["id"]
    response = api.patch("/me/profile", json={"role": "admin"}, headers=bearer(UUID(account_id)))
    assert response.status_code == 422
    assert profile_row(db_engine, account_id)["role"] == "player"


def test_administrator_role_is_read_from_the_profile(
    api: TestClient, new_email: Callable[[], str], db_engine: Engine
) -> None:
    # The token carries no application role; promoting the profile is what makes an admin.
    account_id = register(api, new_email()).json()["id"]
    with db_engine.begin() as connection:
        connection.execute(
            text("update public.user_profiles set role = 'admin' where id = :id"),
            {"id": account_id},
        )
    headers = bearer(UUID(account_id))
    assert api.get("/me", headers=headers).json()["role"] == "admin"
    assert api.patch("/me/profile", json={"skill_level": 4}, headers=headers).status_code == 403


def test_protected_endpoints_require_a_token(api: TestClient) -> None:
    assert api.get("/me").status_code == 401
    assert api.patch("/me/profile", json={"skill_level": 2}).status_code == 401
