"""Database access plumbing for the data-access layer (PA3 Section 4.2.5).

Only repositories use the connection. Services receive repositories and a UnitOfWork,
so unit tests can replace them with in-memory fakes. Integration tests override
get_connection with a connection whose transaction is rolled back after each test.
"""

from collections.abc import AsyncIterator

from anyio import CapacityLimiter
from fastapi import Request
from fastapi.concurrency import contextmanager_in_threadpool
from sqlalchemy import Connection, Engine, create_engine

from app.core.config import Settings

_DB_POOL_SIZE = 5
_DB_MAX_OVERFLOW = 5


def create_db_gate() -> CapacityLimiter:
    return CapacityLimiter(_DB_POOL_SIZE + _DB_MAX_OVERFLOW)


def create_db_engine(settings: Settings) -> Engine | None:
    """Create the engine lazily; None when DATABASE_URL is not configured (e.g. /health only)."""
    url = settings.database_url.get_secret_value()
    if not url:
        return None
    return create_engine(
        url, pool_pre_ping=True, pool_size=_DB_POOL_SIZE, max_overflow=_DB_MAX_OVERFLOW
    )


async def get_connection(request: Request) -> AsyncIterator[Connection]:
    """FastAPI dependency: one connection and one transaction per request.

    The transaction commits when the request handler returns and rolls back on an exception.
    "Before the response is sent" depends on the scope set by DbConnection (app/api/deps.py).
    """
    engine: Engine | None = request.app.state.engine
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured")
    # Queue outside the worker pool so waiting for a connection cannot starve the
    # synchronous handlers that already own one (NFR-08).
    async with (
        request.app.state.db_gate,
        contextmanager_in_threadpool(engine.begin()) as connection,
    ):
        yield connection
