"""Court Claims against PostgreSQL: SqlClaimRepository, UnitOfWork and ClaimService together
(BR-04, BR-07, BR-09, ADR-003, ADR-004, NFR-08). Each test runs in a rolled-back transaction,
except the concurrency test, which commits and cleans up (docs/test/test-conventions.md).

The claims are on a day in the past. The API never creates a claim that starts in the past
(check_interval: in_past), so data committed on the same database by e2e runs or local use can
never overlap these intervals and make a test fail.
"""

import threading
import time
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from app.api.deps import get_claim_service, get_unit_of_work
from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind
from app.domain.errors import IntervalTaken
from app.domain.interval import CourtInterval
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.timezone import BUSINESS_TZ
from app.repositories.claims import SqlClaimRepository
from app.repositories.database import get_connection
from app.repositories.unit_of_work import LockOrderError, UnitOfWork
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository
from app.services.claim_service import ClaimService
from app.services.ports import ClaimOverlap
from tests.integration.conftest import court_id, create_player

pytestmark = pytest.mark.db


def at(hour: int, minute: int = 0, second: int = 0, day: int = 10) -> datetime:
    """An instant on a day in June 2025, in Asia/Ho_Chi_Minh (see the module docstring)."""
    return datetime(2025, 6, day, hour, minute, second, tzinfo=BUSINESS_TZ)


NOW = at(10)


def new_claim(
    court: int,
    owner: UUID,
    start: datetime,
    end: datetime,
    *,
    kind: ClaimKind = ClaimKind.TEMPORARY_HOLD,
    created_at: datetime = NOW,
    expires_at: datetime | None = None,
) -> NewClaim:
    return NewClaim(
        court_id=court,
        owner_id=owner,
        interval=CourtInterval(court, start, end),
        kind=kind,
        created_at=created_at,
        expires_at=expires_at or at(13),
    )


def stored(db: Connection, claim_id: int) -> dict:
    row = db.execute(
        text(
            "select court_id, owner_id, kind, status, lower(period) as start_at,"
            " upper(period) as end_at, expires_at, created_at"
            " from public.court_claims where id = :id"
        ),
        {"id": claim_id},
    ).one()
    return row._asdict()


def add_booking(db: Connection, court: int, owner: UUID, start: datetime, end: datetime) -> int:
    return db.execute(
        text(
            "insert into public.court_claims (court_id, owner_id, period, kind, created_at)"
            " values (:court, :owner, tstzrange(:start, :end, '[)'), 'booking', :created)"
            " returning id"
        ),
        {"court": court, "owner": owner, "start": start, "end": end, "created": at(7)},
    ).scalar_one()


# --- SqlClaimRepository -----------------------------------------------------------------------


def test_insert_stores_an_active_claim_with_the_server_times(db: Connection) -> None:
    owner, court = create_player(db), court_id(db, "Court 1")
    claims = SqlClaimRepository(db)
    claim_id = claims.insert(new_claim(court, owner, at(19), at(21)))
    row = stored(db, claim_id)
    assert (row["court_id"], row["owner_id"], row["kind"], row["status"]) == (
        court,
        owner,
        "temporary_hold",
        "active",
    )
    assert (row["start_at"], row["end_at"]) == (at(19), at(21))
    assert (row["created_at"], row["expires_at"]) == (NOW, at(13))  # from the Clock, not now()


def test_an_overlap_is_reported_and_the_transaction_stays_usable(db: Connection) -> None:
    owner, court = create_player(db), court_id(db, "Court 2")
    claims = SqlClaimRepository(db)
    claims.insert(new_claim(court, owner, at(19), at(21)))

    with pytest.raises(ClaimOverlap):
        claims.insert(new_claim(court, owner, at(20), at(22), kind=ClaimKind.SOFT_LOCK))
    # The savepoint was rolled back, not the request's transaction.
    count = db.execute(
        text("select count(*) from public.court_claims where court_id = :c"), {"c": court}
    ).scalar_one()
    assert count == 1


def test_other_integrity_errors_are_not_reported_as_an_overlap(db: Connection) -> None:
    court = court_id(db, "Court 3")
    with pytest.raises(IntegrityError) as error:
        SqlClaimRepository(db).insert(new_claim(court, uuid4(), at(19), at(20)))  # no profile
    assert "court_claims_owner_id_fkey" in str(error.value.orig)


def test_an_elapsed_hold_blocks_inserts_until_it_is_expired(db: Connection) -> None:
    # Why expire_stale exists: the exclusion constraint only sees the stored status (ADR-004).
    owner, other, court = create_player(db), create_player(db), court_id(db, "Court 4")
    claims = SqlClaimRepository(db)
    old_id = claims.insert(new_claim(court, owner, at(19), at(20), expires_at=at(13)))
    later = at(13)  # the hold expired exactly now
    newer = new_claim(court, other, at(19), at(20), created_at=later, expires_at=at(14))

    with pytest.raises(ClaimOverlap):
        claims.insert(newer)
    assert claims.expire_stale(court, at(19), at(20), later) == 1
    assert stored(db, old_id)["status"] == "expired"
    assert stored(db, claims.insert(newer))["owner_id"] == other


def test_expire_stale_only_touches_elapsed_holds_and_soft_locks_of_the_interval(
    db: Connection,
) -> None:
    owner = create_player(db)
    court, other_court = court_id(db, "Court 1"), court_id(db, "Court 2")
    claims = SqlClaimRepository(db)
    ids = {
        "elapsed hold": claims.insert(new_claim(court, owner, at(18), at(19), expires_at=at(11))),
        "elapsed lock": claims.insert(
            new_claim(court, owner, at(19), at(20), kind=ClaimKind.SOFT_LOCK, expires_at=at(10, 15))
        ),
        "valid hold": claims.insert(new_claim(court, owner, at(20), at(21), expires_at=at(14))),
        "adjacent elapsed": claims.insert(
            new_claim(court, owner, at(21), at(22), expires_at=at(11))
        ),
        "other court": claims.insert(
            new_claim(other_court, owner, at(18), at(19), expires_at=at(11))
        ),
        "booking": add_booking(db, court, owner, at(17), at(18)),
    }

    changed = claims.expire_stale(court, at(17), at(21), at(12))

    status = {name: stored(db, claim_id)["status"] for name, claim_id in ids.items()}
    assert changed == 2
    assert status == {
        "elapsed hold": "expired",
        "elapsed lock": "expired",
        "valid hold": "active",
        "adjacent elapsed": "active",  # [21, 22) does not overlap [17, 21)
        "other court": "active",
        "booking": "active",
    }


def test_count_valid_holds_counts_only_the_owners_blocking_holds(db: Connection) -> None:
    owner, other = create_player(db), create_player(db)
    court = court_id(db, "Court 3")
    claims = SqlClaimRepository(db)
    claims.insert(new_claim(court, owner, at(18), at(19), expires_at=at(13)))  # valid
    claims.insert(new_claim(court, owner, at(19), at(20), expires_at=at(12)))  # expires at 12:00
    claims.insert(
        new_claim(court, owner, at(20), at(21), kind=ClaimKind.SOFT_LOCK, expires_at=at(10, 15))
    )
    claims.insert(new_claim(court, other, at(21), at(22), expires_at=at(13)))
    add_booking(db, court, owner, at(16), at(17))
    expired = claims.insert(new_claim(court, owner, at(15), at(16), expires_at=at(13)))
    db.execute(
        text("update public.court_claims set status = 'expired' where id = :id"), {"id": expired}
    )

    assert claims.count_valid_holds(owner, at(11, 59, 59)) == 2
    assert claims.count_valid_holds(owner, at(12)) == 1  # BR-07: valid while now < deadline
    assert claims.count_valid_holds(owner, at(13)) == 0
    assert claims.count_valid_holds(other, at(12)) == 1


# --- UnitOfWork -------------------------------------------------------------------------------


def insert_post(db: Connection, claim_id: int) -> int:
    return db.execute(
        text(
            "insert into public.recruitment_posts"
            " (claim_id, title, skill_min, skill_max, host_group_headcount, additional_places)"
            " values (:claim, 'Evening doubles', 3, 5, 2, 2) returning id"
        ),
        {"claim": claim_id},
    ).scalar_one()


def test_lock_post_reports_whether_the_post_exists(db: Connection) -> None:
    owner, court = create_player(db), court_id(db, "Court 1")
    post = insert_post(db, SqlClaimRepository(db).insert(new_claim(court, owner, at(19), at(20))))
    uow = UnitOfWork(db)
    assert uow.lock_post(post) is True
    assert uow.lock_post(post + 1_000_000) is False


@pytest.mark.parametrize(
    ("first", "second"),
    [("post", "account"), ("post", "venue"), ("account", "venue")],
)
def test_locks_must_follow_the_global_order(db: Connection, first: str, second: str) -> None:
    player = create_player(db)
    uow = UnitOfWork(db)
    take = {
        "venue": lambda: uow.lock_venue("share"),
        "account": lambda: uow.lock_account(player),
        "post": lambda: uow.lock_post(1),
    }
    take[first]()
    with pytest.raises(LockOrderError):
        take[second]()


def test_the_documented_order_and_repeated_locks_are_accepted(db: Connection) -> None:
    player, other = create_player(db), create_player(db)
    uow = UnitOfWork(db)
    assert uow.venue_locked is False
    uow.lock_venue("update")
    uow.lock_venue("share")  # nothing to add after an update lock, but harmless
    uow.lock_account(player)
    uow.lock_account(other)
    uow.lock_post(1)
    assert uow.venue_locked is True


def test_a_venue_share_lock_is_never_upgraded(db: Connection) -> None:
    # Two transactions holding "share" that both ask for "update" would deadlock.
    uow = UnitOfWork(db)
    uow.lock_venue("share")
    uow.lock_venue("share")
    with pytest.raises(LockOrderError, match="upgraded"):
        uow.lock_venue("update")


# --- ClaimService with the real repositories --------------------------------------------------


def claim_service(db: Connection) -> tuple[ClaimService, UnitOfWork]:
    uow = UnitOfWork(db)
    service = ClaimService(
        SqlVenueRepository(db),
        SqlCourtRepository(db),
        SqlClaimRepository(db),
        uow,
        DEFAULT_POLICY,
    )
    return service, uow


def test_a_claim_over_an_expired_hold_succeeds_and_a_valid_one_is_rejected(
    db: Connection,
) -> None:
    host, player = create_player(db), create_player(db)
    court = court_id(db, "Court 2")
    old = SqlClaimRepository(db).insert(new_claim(court, host, at(19), at(21), expires_at=at(13)))
    service, uow = claim_service(db)
    uow.lock_venue("share")

    # 12:59:59: the hold is still valid, so a competing soft lock gets 409 (AC-12, AC-28).
    early = at(12, 59, 59)
    interval = service.check_interval(court, at(19), at(20), early)
    lock = NewClaim(
        court_id=court,
        owner_id=player,
        interval=interval,
        kind=ClaimKind.SOFT_LOCK,
        created_at=early,
        expires_at=early + DEFAULT_POLICY.soft_lock_duration,
    )
    with pytest.raises(IntervalTaken):
        service.place(lock, early)
    assert stored(db, old)["status"] == "active"

    # 13:00:00: the hold expired; the same interval can be claimed (AC-08, AC-29).
    lock = NewClaim(
        court_id=court,
        owner_id=player,
        interval=service.check_interval(court, at(19), at(20), at(13)),
        kind=ClaimKind.SOFT_LOCK,
        created_at=at(13),
        expires_at=at(13, 15),
    )
    new_id = service.place(lock, at(13))
    assert stored(db, old)["status"] == "expired"
    assert stored(db, new_id)["kind"] == "soft_lock"


def test_a_request_shares_one_unit_of_work_with_the_claim_service(make_app, db: Connection) -> None:
    # ClaimService trusts the request's UnitOfWork to know that the venue is locked, so FastAPI
    # must give the handler and the service the same instance (dependency cache).
    app = make_app("local")
    app.dependency_overrides[get_connection] = lambda: db
    owner, court = create_player(db), court_id(db, "Court 3")

    @app.post("/_probe/claim")
    def probe(
        uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
        claims: Annotated[ClaimService, Depends(get_claim_service)],
    ) -> dict[str, int]:
        uow.lock_venue("share")
        interval = claims.check_interval(court, at(19), at(20), NOW)
        claim = NewClaim(
            court_id=court,
            owner_id=owner,
            interval=interval,
            kind=ClaimKind.TEMPORARY_HOLD,
            created_at=NOW,
            expires_at=at(13),
        )
        return {"claim_id": claims.place(claim, NOW)}

    client = TestClient(app)
    first = client.post("/_probe/claim")
    assert first.status_code == 200, first.text
    assert stored(db, first.json()["claim_id"])["owner_id"] == owner

    again = client.post("/_probe/claim")  # the same interval, still held until 13:00
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "interval_taken"


# --- NFR-08: two concurrent claims on one interval -------------------------------------------


@pytest.fixture
def committed_players(db_engine: Engine) -> Iterator[list[UUID]]:
    """Two players committed outside the test transaction; removed with their claims after."""
    with db_engine.begin() as connection:
        players = [create_player(connection), create_player(connection)]
    yield players
    with db_engine.begin() as connection:
        params = {"ids": players}
        connection.execute(
            text("delete from public.court_claims where owner_id = any(:ids)"), params
        )
        connection.execute(text("delete from public.user_profiles where id = any(:ids)"), params)
        connection.execute(text("delete from auth.users where id = any(:ids)"), params)


def test_two_concurrent_claims_on_one_interval_give_exactly_one_winner(
    db_engine: Engine, committed_players: list[UUID]
) -> None:
    first_owner, second_owner = committed_players
    # Another past day than the rolled-back tests, so they never wait on these committed rows.
    start, end = at(19, day=20), at(21, day=20)

    with db_engine.connect() as setup:
        court = court_id(setup, "Court 4")

    outcome: dict[str, object] = {}
    second_pid: list[int] = []
    pid_known = threading.Event()

    def second_request() -> None:
        with db_engine.begin() as connection:
            second_pid.append(connection.execute(text("select pg_backend_pid()")).scalar_one())
            pid_known.set()
            try:
                # Waits for the first transaction's uncommitted row, then sees it committed.
                SqlClaimRepository(connection).insert(
                    new_claim(court, second_owner, at(20, day=20), end)
                )
                outcome["second"] = "inserted"
            except ClaimOverlap:
                outcome["second"] = "overlap"

    def waits_for_a_lock(pid: int) -> bool:
        """Poll pg_stat_activity until the backend waits on a lock (up to 10 s)."""
        deadline = time.monotonic() + 10
        with db_engine.connect() as monitor:
            while time.monotonic() < deadline:
                event = monitor.execute(
                    text("select wait_event_type from pg_stat_activity where pid = :pid"),
                    {"pid": pid},
                ).scalar_one_or_none()
                if event == "Lock":
                    return True
                monitor.rollback()  # a fresh snapshot of pg_stat_activity on the next read
                time.sleep(0.05)
        return False

    worker = threading.Thread(target=second_request)
    waited = False
    try:
        with db_engine.begin() as first:
            winner = SqlClaimRepository(first).insert(new_claim(court, first_owner, start, end))
            worker.start()
            if pid_known.wait(timeout=10):
                # The competing insert really is concurrent: it waits for the first commit.
                waited = waits_for_a_lock(second_pid[0])
    finally:
        # Whatever happened above, the second transaction ends before the fixture cleans up.
        if worker.ident is not None:
            worker.join(timeout=10)

    assert waited, "the second insert never waited for the first transaction"
    assert not worker.is_alive()
    assert outcome == {"second": "overlap"}
    with db_engine.connect() as check:
        rows = check.execute(
            text(
                "select id from public.court_claims"
                " where court_id = :c and status = 'active' and period && tstzrange(:s, :e)"
            ),
            {"c": court, "s": start, "e": end},
        ).scalars()
        assert list(rows) == [winner]
