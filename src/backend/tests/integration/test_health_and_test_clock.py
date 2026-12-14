"""API-level tests without a database: health, test-clock registration (TR2) and auth (NFR-11)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.api.deps import CurrentAccountId
from tests.conftest import TEST_JWT_SECRET


@pytest.mark.parametrize("app_env", ["local", "test", "production"])
def test_health_returns_200_in_every_environment(make_app, app_env: str) -> None:
    response = TestClient(make_app(app_env)).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.parametrize("app_env", ["local", "production"])
def test_test_clock_is_not_registered_outside_test(make_app, app_env: str) -> None:
    """PA4 TC-13 and TR2: with the production configuration the test clock does not exist."""
    client = TestClient(make_app(app_env))
    assert client.get("/test/clock").status_code == 404
    body = {"now": "2026-12-08T10:00:00+07:00"}
    assert client.put("/test/clock", json=body).status_code == 404
    assert "/test/clock" not in client.get("/openapi.json").json()["paths"]


def test_test_clock_sets_and_resets_server_time(make_app) -> None:
    app = make_app("test")
    app.dependency_overrides.clear()  # use the real TestClock of APP_ENV=test
    client = TestClient(app)

    response = client.put("/test/clock", json={"now": "2026-12-08T10:15:00+07:00"})
    assert response.status_code == 200
    assert response.json() == {"now": "2026-12-08T10:15:00+07:00", "frozen": True}
    assert client.get("/test/clock").json()["frozen"] is True
    assert app.state.clock.now() == datetime(2026, 12, 8, 3, 15, tzinfo=UTC)

    assert client.delete("/test/clock").json()["frozen"] is False


def test_test_clock_rejects_a_time_without_time_zone(make_app) -> None:
    client = TestClient(make_app("test"))
    assert client.put("/test/clock", json={"now": "2026-12-08T10:15:00"}).status_code == 422


def test_protected_route_requires_a_valid_token(make_app) -> None:
    app = make_app("local")

    @app.get("/_probe")
    def probe(account_id: CurrentAccountId) -> dict[str, str]:
        return {"account_id": str(account_id)}

    client = TestClient(app)
    assert client.get("/_probe").status_code == 401
    assert client.get("/_probe", headers={"Authorization": "Bearer forged"}).status_code == 401

    account_id = uuid4()
    token = jwt.encode(
        {
            "sub": str(account_id),
            "aud": "authenticated",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    response = client.get("/_probe", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {"account_id": str(account_id)}


def test_cors_allows_listed_origins_and_preview_regex(make_app) -> None:
    app = make_app(
        "test",
        cors_origins="https://padminton.vercel.app",
        cors_origin_regex=r"https://padminton-[a-z0-9-]+\.vercel\.app",
    )
    client = TestClient(app)

    def allowed(origin: str) -> str | None:
        response = client.get("/health", headers={"Origin": origin})
        return response.headers.get("access-control-allow-origin")

    assert allowed("https://padminton.vercel.app") == "https://padminton.vercel.app"
    preview = "https://padminton-git-feat-x-team.vercel.app"
    assert allowed(preview) == preview
    assert allowed("https://evil.example") is None
