"""The shared error format and the access dependencies, without a database (NFR-11)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.api.deps import AdminActor, CurrentActor, get_account_repository
from app.domain.enums import Role
from app.domain.errors import Conflict, FieldError, InvalidInput, NotFound, SaveFailed
from tests.conftest import TEST_JWT_SECRET
from tests.unit.fakes import FakeAccounts, player


def token_for(account_id: UUID) -> str:
    claims = {
        "sub": str(account_id),
        "aud": "authenticated",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return jwt.encode(claims, TEST_JWT_SECRET, algorithm="HS256")


@pytest.fixture
def accounts() -> FakeAccounts:
    return FakeAccounts()


@pytest.fixture
def client(make_app, accounts: FakeAccounts) -> TestClient:
    app = make_app("local")
    app.dependency_overrides[get_account_repository] = lambda: accounts

    @app.get("/_probe/actor")
    def who_am_i(actor: CurrentActor) -> dict[str, str]:
        return {"role": actor.role.value}

    @app.get("/_probe/admin")
    def admin_only(actor: AdminActor) -> dict[str, str]:
        return {"role": actor.role.value}

    @app.get("/_probe/raise/{kind}")
    def raise_error(kind: str) -> None:
        errors = {
            "invalid": InvalidInput([FieldError("email", "email_taken", "In use.")]),
            "conflict": Conflict("Interval taken."),
            "missing": NotFound("No such post."),
            "save": SaveFailed("Could not save."),
        }
        raise errors[kind]

    return TestClient(app)


def test_missing_and_forged_tokens_get_401_in_the_shared_format(client: TestClient) -> None:
    for headers in ({}, {"Authorization": "Bearer forged"}):
        response = client.get("/_probe/actor", headers=headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json()["error"]["code"] == "unauthorized"


def test_valid_token_without_a_profile_is_401(client: TestClient) -> None:
    response = client.get(
        "/_probe/actor", headers={"Authorization": f"Bearer {token_for(uuid4())}"}
    )
    assert response.status_code == 401


def test_role_comes_from_the_profile_and_admin_routes_reject_players(
    client: TestClient, accounts: FakeAccounts
) -> None:
    now = datetime.now(UTC)
    the_player = accounts.add(player(now))
    the_admin = accounts.add(player(now, role=Role.ADMIN))

    as_player = {"Authorization": f"Bearer {token_for(the_player.account_id)}"}
    as_admin = {"Authorization": f"Bearer {token_for(the_admin.account_id)}"}

    assert client.get("/_probe/actor", headers=as_player).json() == {"role": "player"}
    forbidden = client.get("/_probe/admin", headers=as_player)
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "forbidden"
    assert client.get("/_probe/admin", headers=as_admin).json() == {"role": "admin"}


@pytest.mark.parametrize(
    ("kind", "status", "code"),
    [
        ("invalid", 422, "invalid_input"),
        ("conflict", 409, "conflict"),
        ("missing", 404, "not_found"),
        ("save", 500, "save_failed"),
    ],
)
def test_domain_errors_map_to_one_status_and_shape(
    client: TestClient, kind: str, status: int, code: str
) -> None:
    response = client.get(f"/_probe/raise/{kind}")
    assert response.status_code == status
    body = response.json()["error"]
    assert body["code"] == code
    assert isinstance(body["message"], str)
    if kind == "invalid":
        assert body["fields"] == [{"field": "email", "code": "email_taken", "message": "In use."}]


def test_unexpected_errors_are_logged_and_hidden(
    make_app, caplog: pytest.LogCaptureFixture
) -> None:
    app = make_app("local")

    @app.get("/_probe/crash")
    def crash() -> None:
        raise RuntimeError("database password is wrong")

    response = TestClient(app, raise_server_exceptions=False).get("/_probe/crash")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "password" not in response.text  # internal details never reach the client
    assert "RuntimeError" in caplog.text


def test_malformed_requests_use_the_same_shape(client: TestClient) -> None:
    unknown = client.get("/no-such-route")
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "not_found"

    bad_body = client.post("/auth/register", json={"skill_level": "3", "role": "admin"})
    assert bad_body.status_code == 422
    fields = {f["field"]: f["code"] for f in bad_body.json()["error"]["fields"]}
    assert fields == {"skill_level": "int_type", "role": "extra_forbidden"}
