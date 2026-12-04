"""One request = one transaction (src/backend/README.md, "Transactions").

Features rely on this: when a handler has already written and then fails, nothing it wrote may
remain (e.g. a claim saved before a conflict is detected). Checked against PostgreSQL for a
business error (409) and for an unexpected exception (500).
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.api.deps import DbConnection
from app.core.config import Settings
from app.domain.errors import Conflict
from app.main import create_app

pytestmark = pytest.mark.db

_RENAME_VENUE = text("update public.venues set name = 'Written before the error' where id = 1")


@pytest.fixture
def client(db_engine: Engine) -> Iterator[TestClient]:
    if not os.environ.get("DATABASE_URL"):
        pytest.fail("DATABASE_URL is required")
    app = create_app(Settings(_env_file=None))  # type: ignore[call-arg]

    @app.post("/_probe/write-then-conflict")
    def write_then_conflict(connection: DbConnection) -> None:
        connection.execute(_RENAME_VENUE)
        raise Conflict("The interval was taken meanwhile.")

    @app.post("/_probe/write-then-crash")
    def write_then_crash(connection: DbConnection) -> None:
        connection.execute(_RENAME_VENUE)
        raise RuntimeError("unexpected")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.state.engine.dispose()


def venue_name(db_engine: Engine) -> str:
    with db_engine.connect() as connection:
        return connection.execute(text("select name from public.venues where id = 1")).scalar_one()


@pytest.mark.parametrize(
    ("path", "status"), [("/_probe/write-then-conflict", 409), ("/_probe/write-then-crash", 500)]
)
def test_a_failed_request_leaves_no_partial_write(
    client: TestClient, db_engine: Engine, path: str, status: int
) -> None:
    before = venue_name(db_engine)
    assert client.post(path).status_code == status
    assert venue_name(db_engine) == before
