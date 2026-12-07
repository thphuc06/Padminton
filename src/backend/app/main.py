"""FastAPI application factory (PA3 ADR-001: one modular-monolith API).

Layers: api (routes, auth) -> services (business rules, transactions) -> repositories
(data access). Feature routers are added to `api/routes` and included below.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.auth_admin import SupabaseIdentityProvider
from app.adapters.image_store import SupabaseImageStore
from app.adapters.token_adapter import TokenAdapter
from app.api.errors import install_error_handlers
from app.api.routes import accounts, board, bookings, courts, facility, health, posts, test_clock
from app.api.routes.join_requests import router as join_requests_router
from app.api.routes.notifications import router as notifications_router
from app.core.clock import Clock, SystemClock, TestClock
from app.core.config import Settings, get_settings
from app.repositories.database import create_db_engine, create_db_gate


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(title="Padminton API", version="0.1.0")
    app.state.settings = settings
    app.state.engine = create_db_engine(settings)
    app.state.db_gate = create_db_gate()
    app.state.token_adapter = TokenAdapter(settings)
    app.state.identity_provider = SupabaseIdentityProvider(settings)
    app.state.image_store = SupabaseImageStore(settings)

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

    install_error_handlers(app)

    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(courts.router)
    app.include_router(bookings.router)
    app.include_router(facility.router)
    app.include_router(posts.router)
    app.include_router(board.router)
    app.include_router(join_requests_router)
    app.include_router(notifications_router)
    if settings.test_clock_enabled:
        # Never registered in production (PA4 TR2).
        app.include_router(test_clock.router)

    return app


app = create_app()
