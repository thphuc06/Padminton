"""Database fixtures for integration tests (docs/test/test-conventions.md).

Tests marked `@pytest.mark.db` need the local Supabase stack, built with
`supabase db reset` (migrations + seed.sql). Without DATABASE_URL they are skipped locally;
in CI (REQUIRE_DB=1) a missing database fails the run instead of skipping silently.
"""

import json
import os
from collections.abc import Iterator
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, Engine, create_engine, text

from app.cli.seed import sqlalchemy_url


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        if os.environ.get("REQUIRE_DB") == "1":
            pytest.fail("DATABASE_URL is required (REQUIRE_DB=1)")
        pytest.skip("DATABASE_URL not set; start the local Supabase stack to run db tests")
    engine = create_engine(sqlalchemy_url(url))
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine: Engine) -> Iterator[Connection]:
    """A connection inside a transaction that is rolled back after the test."""
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def create_player(
    db: Connection, *, display_name: str = "Test Player", metadata_role: str | None = None
) -> UUID:
    """Insert an auth identity; the trigger creates its profile (rolled back with the test)."""
    user_id = uuid4()
    metadata = {"display_name": display_name, "phone": "0909000000", "skill_level": 3}
    if metadata_role:
        metadata["role"] = metadata_role
    db.execute(
        text(
            "insert into auth.users (id, email, aud, role, raw_user_meta_data)"
            " values (:id, :email, 'authenticated', 'authenticated', cast(:meta as jsonb))"
        ),
        {"id": user_id, "email": f"{user_id}@test.invalid", "meta": json.dumps(metadata)},
    )
    return user_id


def court_id(db: Connection, name: str = "Court 1") -> int:
    return db.execute(
        text("select id from public.courts where name = :n"), {"n": name}
    ).scalar_one()
