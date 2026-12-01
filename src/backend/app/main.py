"""FastAPI application factory (PA3 ADR-001: one modular-monolith API).

Layers: api (routes, auth) -> services (business rules, transactions) -> repositories
(data access). Feature routers are added to `api/routes` and included below.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.token_adapter import TokenAdapter
from app.api.routes import health, test_clock
from app.core.clock import Clock, SystemClock, TestClock
from app.core.config import Settings, get_settings
from app.repositories.database import create_db_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(title="Padminton API", version="0.1.0")
    app.state.settings = settings
    app.state.engine = create_db_engine(settings)
    app.state.token_adapter = TokenAdapter(settings)

    clock: Clock = TestClock() if settings.test_clock_enabled else SystemClock()
    app.state.clock = clock

    if settings.cors_origin_list or settings.cors_origin_regex:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_origin_regex=settings.cors_origin_regex or None,
            allow_methods=["*"],
            allow_headers=["Authorization", "Content-Type"],
        )

    app.include_router(health.router)
    if settings.test_clock_enabled:
        # Never registered in production (PA4 TR2).
        app.include_router(test_clock.router)

    return app


app = create_app()
