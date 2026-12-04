"""Database access plumbing for the data-access layer (PA3 Section 4.2.5).

Only repositories use the connection. Services receive repositories and a UnitOfWork,
so unit tests can replace them with in-memory fakes. Integration tests override
get_connection with a connection whose transaction is rolled back after each test.
"""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Connection, Engine, create_engine

from app.core.config import Settings


def create_db_engine(settings: Settings) -> Engine | None:
    """Create the engine lazily; None when DATABASE_URL is not configured (e.g. /health only)."""
    url = settings.database_url.get_secret_value()
    if not url:
        return None
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


def get_connection(request: Request) -> Iterator[Connection]:
    """FastAPI dependency: one connection and one transaction per request.

    The transaction commits when the request handler returns and rolls back on an exception.
    "Before the response is sent" depends on the scope set by DbConnection (app/api/deps.py).
    """
    engine: Engine | None = request.app.state.engine
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured")
    with engine.begin() as connection:
        yield connection
