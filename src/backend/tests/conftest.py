"""Shared fixtures. Conventions: docs/test/test-conventions.md."""

from collections.abc import Callable
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.clock import BUSINESS_TZ, FrozenClock, get_clock
from app.core.config import AppEnv, Settings
from app.main import create_app

TEST_JWT_SECRET = "unit-test-secret-not-used-anywhere-else-0123456789"


@pytest.fixture
def frozen_clock() -> FrozenClock:
    """10:00:00 on 08/12/2026 in Asia/Ho_Chi_Minh. Move it with .set() or .advance()."""
    return FrozenClock(datetime(2026, 12, 8, 10, 0, 0, tzinfo=BUSINESS_TZ))


@pytest.fixture
def make_settings() -> Callable[..., Settings]:
    def _make(app_env: AppEnv = "local", **overrides: object) -> Settings:
        values: dict[str, object] = {
            "app_env": app_env,
            "supabase_url": "",
            "supabase_jwt_secret": TEST_JWT_SECRET,
            "database_url": "",
            "cors_origins": "",
        }
        values.update(overrides)
        return Settings(_env_file=None, **values)  # type: ignore[arg-type]

    return _make


@pytest.fixture
def make_app(
    make_settings: Callable[..., Settings], frozen_clock: FrozenClock
) -> Callable[..., FastAPI]:
    def _make(app_env: AppEnv = "local", **overrides: object) -> FastAPI:
        app = create_app(make_settings(app_env, **overrides))
        app.dependency_overrides[get_clock] = lambda: frozen_clock
        return app

    return _make


@pytest.fixture
def client(make_app: Callable[..., FastAPI]) -> TestClient:
    return TestClient(make_app("local"))
