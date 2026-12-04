"""Concurrent recruitment posts against PostgreSQL (NFR-08, BR-04, BR-09; AC-28, AC-30).

Two transactions really overlap (tests/integration/concurrency.py): the first one commits only
after PostgreSQL reports the second one waiting on its lock. The rows are committed, so the
test cleans up by account afterwards (docs/test/test-conventions.md). Sessions are on a past day
that no API call can claim, so local data never interferes.
"""

from collections.abc import Iterator
from datetime import datetime
from uuid import UUID

import pytest
from sqlalchemy import Connection, Engine, text

from app.core.clock import BUSINESS_TZ, FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import HoldLimitReached, IntervalTaken
from app.domain.policy_parameters import DEFAULT_POLICY
from app.repositories.claims import SqlClaimRepository
from app.repositories.posts import SqlPostRepository
from app.repositories.unit_of_work import UnitOfWork
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository
from app.services.claim_service import ClaimService
from app.services.recruitment_service import RecruitmentService
from tests.integration.concurrency import race
from tests.integration.conftest import court_id, create_player
from tests.unit.fakes import FakeImageStore

pytestmark = pytest.mark.db

FIELDS = {
    "title": "Evening doubles",
    "description": None,
    "skill_min": 2,
    "skill_max": 4,
    "host_group_headcount": 2,
    "additional_places": 2,
}


def at(hour: int) -> datetime:
    return datetime(2025, 6, 21, hour, tzinfo=BUSINESS_TZ)


def service_on(connection: Connection) -> RecruitmentService:
    """The service as a request builds it, on one connection (one transaction)."""
    uow = UnitOfWork(connection)
    claims = ClaimService(
        SqlVenueRepository(connection),
        SqlCourtRepository(connection),
        SqlClaimRepository(connection),
        uow,
        DEFAULT_POLICY,
    )
    return RecruitmentService(
        SqlPostRepository(connection),
        claims,
        SqlClaimRepository(connection),
        SqlVenueRepository(connection),
        FakeImageStore(),
        uow,
        AccessPolicy(),
        FrozenClock(at(10)),
        DEFAULT_POLICY,
    )


@pytest.fixture
def players(db_engine: Engine) -> Iterator[list[UUID]]:
    with db_engine.begin() as connection:
        ids = [create_player(connection), create_player(connection)]
    yield ids
    with db_engine.begin() as connection:
        params = {"ids": ids}
        connection.execute(
            text(
                "delete from public.recruitment_posts where claim_id in"
                " (select id from public.court_claims where owner_id = any(:ids))"
            ),
            params,
        )
        connection.execute(
            text("delete from public.court_claims where owner_id = any(:ids)"), params
        )
        connection.execute(text("delete from public.user_profiles where id = any(:ids)"), params)
        connection.execute(text("delete from auth.users where id = any(:ids)"), params)


def test_ac28_two_posts_on_one_interval_give_exactly_one_hold(
    db_engine: Engine, players: list[UUID]
) -> None:
    first_host, second_host = (Actor(p, Role.PLAYER) for p in players)
    with db_engine.connect() as connection:
        court = court_id(connection, "Court 4")

    result = race(
        db_engine,
        lambda c: service_on(c).create_post(first_host, court, at(19), at(21), FIELDS, []),
        lambda c: service_on(c).create_post(second_host, court, at(20), at(21), FIELDS, []),
    )

    assert result.waited, f"the second post never waited for the first one: {result.trace}"
    assert result.outcome == IntervalTaken.__name__
    with db_engine.connect() as connection:
        holds = connection.execute(
            text(
                "select c.owner_id from public.recruitment_posts p"
                " join public.court_claims c on c.id = p.claim_id"
                " where c.court_id = :court and c.status = 'active'"
                "   and c.period && tstzrange(:start, :end)"
            ),
            {"court": court, "start": at(19), "end": at(21)},
        ).scalars()
        assert list(holds) == [first_host.account_id]


def test_ac30_parallel_posts_of_one_host_cannot_exceed_the_hold_limit(
    db_engine: Engine, players: list[UUID]
) -> None:
    host = Actor(players[0], Role.PLAYER)
    with db_engine.connect() as connection:
        courts = [court_id(connection, name) for name in ("Court 1", "Court 2", "Court 3")]
    with db_engine.begin() as connection:  # one valid hold already (L = 2)
        service_on(connection).create_post(host, courts[0], at(19), at(20), FIELDS, [])

    result = race(
        db_engine,
        lambda c: service_on(c).create_post(host, courts[1], at(19), at(20), FIELDS, []),
        lambda c: service_on(c).create_post(host, courts[2], at(19), at(20), FIELDS, []),
    )

    # The host's account lock makes the second post wait and then count two valid holds.
    assert result.waited, f"the second post never waited for the account lock: {result.trace}"
    assert result.outcome == HoldLimitReached.__name__
    with db_engine.connect() as connection:
        valid = SqlClaimRepository(connection).count_valid_holds(host.account_id, at(10))
    assert valid == 2
