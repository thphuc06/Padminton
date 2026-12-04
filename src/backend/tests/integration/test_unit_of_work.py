"""UnitOfWork row locks against PostgreSQL (PA3 Section 4.2.6). Rolled back after each test."""

import pytest
from sqlalchemy import Connection, text

from app.repositories.unit_of_work import UnitOfWork
from tests.integration.conftest import create_player

pytestmark = pytest.mark.db


def test_venue_and_account_locks_are_taken_in_the_transaction(db: Connection) -> None:
    player = create_player(db)
    uow = UnitOfWork(db)

    uow.lock_venue("update")  # a configuration change takes update first, never share -> update
    uow.lock_account(player)

    locked = db.execute(
        text(
            "select count(*) from pg_locks l join pg_class c on c.oid = l.relation"
            " where l.pid = pg_backend_pid() and c.relname in ('venues', 'user_profiles')"
            " and l.mode = 'RowShareLock'"
        )
    ).scalar_one()
    assert locked == 2
