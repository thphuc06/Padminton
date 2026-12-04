"""Court Claims: NewClaim invariants and ClaimService with in-memory fakes (UC-14; BR-03, BR-04,
BR-07, BR-20; ADR-003, ADR-004; AC-08, AC-11, AC-13, AC-19). Times are in Asia/Ho_Chi_Minh.
"""

from dataclasses import replace
from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.errors import IntervalTaken, InvalidInput, NotFound
from app.domain.interval import CourtInterval
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court
from app.repositories.unit_of_work import LockOrderError
from app.services.claim_service import ClaimService
from tests.unit.fakes import FakeClaimStore, FakeCourts, FakeUnitOfWork, FakeVenues
from tests.unit.test_schedule_rules import VENUE, at

OWNER = uuid4()
OTHER = uuid4()
COURTS = [
    Court(1, "Court 1", None, CourtStatus.ACTIVE),
    Court(2, "Court 2", None, CourtStatus.ACTIVE),
    Court(3, "Court 3", None, CourtStatus.SUSPENDED),
]
NOW = at(10)  # 10:00 on 08/12/2026


def hold(start: int, end: int, *, court_id: int = 1, expires: datetime | None = None) -> NewClaim:
    return NewClaim(
        court_id=court_id,
        owner_id=OWNER,
        interval=CourtInterval(court_id, at(start), at(end)),
        kind=ClaimKind.TEMPORARY_HOLD,
        created_at=NOW,
        expires_at=expires or at(13),
    )


@pytest.fixture
def store() -> FakeClaimStore:
    return FakeClaimStore()


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return FakeUnitOfWork()


@pytest.fixture
def service(store: FakeClaimStore, uow: FakeUnitOfWork) -> ClaimService:
    return ClaimService(FakeVenues(VENUE), FakeCourts(COURTS), store, uow, DEFAULT_POLICY)


@pytest.fixture
def locked(service: ClaimService, uow: FakeUnitOfWork) -> ClaimService:
    uow.lock_venue("share")
    return service


def field_codes(error: pytest.ExceptionInfo[InvalidInput]) -> list[tuple[str, str]]:
    return [(f.field, f.code) for f in error.value.fields]


# --- NewClaim ------------------------------------------------------------------------------


def test_a_hold_and_a_soft_lock_can_be_created() -> None:
    assert hold(19, 21).kind is ClaimKind.TEMPORARY_HOLD
    lock = replace(hold(19, 20), kind=ClaimKind.SOFT_LOCK, expires_at=NOW + timedelta(minutes=15))
    assert lock.expires_at == at(10, 15)


def test_a_booking_is_never_inserted_on_its_own() -> None:
    with pytest.raises(ValueError, match="booking replaces one"):
        replace(hold(19, 20), kind=ClaimKind.BOOKING)


def test_the_interval_must_be_on_the_claimed_court() -> None:
    with pytest.raises(ValueError, match="another court"):
        replace(hold(19, 20), court_id=2)


def test_claim_instants_must_be_timezone_aware() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        replace(hold(19, 20), created_at=datetime(2026, 12, 8, 10))  # noqa: DTZ001


@pytest.mark.parametrize(
    ("expires", "valid"),
    [
        (at(19), True),  # BR-07/BR-20: the expiry may be the start itself
        (at(19, 0, 1), False),  # never after play starts
        (NOW, False),  # expiry must be later than creation
        (NOW + timedelta(seconds=1), True),
    ],
)
def test_the_expiry_lies_between_creation_and_start(expires: datetime, valid: bool) -> None:
    if valid:
        assert hold(19, 20, expires=expires).expires_at == expires
    else:
        with pytest.raises(ValueError, match="expires_at"):
            hold(19, 20, expires=expires)


# --- ClaimService.check_interval (UC-14, BR-03, BR-14) ----------------------------------------


def test_the_fake_unit_of_work_enforces_the_global_lock_order(uow: FakeUnitOfWork) -> None:
    # Service tests rely on it to catch a deadlock-prone order, as the SQL UnitOfWork does.
    uow.lock_account(OWNER)
    with pytest.raises(LockOrderError):
        uow.lock_venue("share")


def test_the_fake_unit_of_work_refuses_a_venue_lock_upgrade() -> None:
    uow = FakeUnitOfWork()
    uow.lock_venue("share")
    with pytest.raises(LockOrderError, match="upgraded"):
        uow.lock_venue("update")


def test_both_operations_require_the_venue_lock_first(service: ClaimService) -> None:
    with pytest.raises(RuntimeError, match="lock_venue"):
        service.check_interval(1, at(19), at(20), NOW)
    with pytest.raises(RuntimeError, match="lock_venue"):
        service.place(hold(19, 20), NOW)


def test_a_valid_interval_is_returned(locked: ClaimService) -> None:
    interval = locked.check_interval(1, at(19), at(21), NOW)
    assert interval == CourtInterval(1, at(19), at(21))


@pytest.mark.parametrize(
    ("court_id", "start", "end", "expected"),
    [
        (1, at(19, 30), at(20, 30), ("start", "not_whole_slots")),
        (1, at(21), at(23), ("start", "outside_operating_hours")),  # AC-11b
        (1, at(9), at(10), ("start", "in_past")),  # AC-11a
        (1, at(10), at(11), ("start", "in_past")),  # start == server time
        (3, at(19), at(20), ("court_id", "court_suspended")),  # AC-11c, AC-19
        (99, at(19), at(20), ("court_id", "not_found")),
        (1, at(20), at(19), ("end", "not_after_start")),
        (1, at(19), at(19), ("end", "not_after_start")),
    ],
)
def test_each_problem_is_reported_on_its_field(
    locked: ClaimService, court_id: int, start: datetime, end: datetime, expected: tuple
) -> None:
    with pytest.raises(InvalidInput) as error:
        locked.check_interval(court_id, start, end, NOW)
    assert field_codes(error) == [expected]


def test_an_interval_across_midnight_is_outside_operating_hours(locked: ClaimService) -> None:
    end = datetime.combine(date(2026, 12, 9), datetime.min.time(), tzinfo=BUSINESS_TZ)
    with pytest.raises(InvalidInput) as error:
        locked.check_interval(1, at(21), end, NOW)
    assert field_codes(error) == [("start", "outside_operating_hours")]


def test_naive_interval_instants_are_a_programming_error(locked: ClaimService) -> None:
    naive = datetime(2026, 12, 8, 19)  # noqa: DTZ001 - deliberately naive
    with pytest.raises(ValueError, match="timezone-aware"):
        locked.check_interval(1, naive, at(20), NOW)
    with pytest.raises(ValueError, match="timezone-aware"):
        locked.check_interval(1, at(19), naive, NOW)


def test_an_unconfigured_venue_is_not_found(store: FakeClaimStore, uow: FakeUnitOfWork) -> None:
    service = ClaimService(FakeVenues(None), FakeCourts(COURTS), store, uow, DEFAULT_POLICY)
    uow.lock_venue("share")
    with pytest.raises(NotFound):
        service.check_interval(1, at(19), at(20), NOW)


# --- ClaimService.place (BR-04, ADR-003, ADR-004) -------------------------------------------


def test_a_free_interval_is_claimed_after_expiring_stale_claims(
    locked: ClaimService, store: FakeClaimStore
) -> None:
    claim_id = locked.place(hold(19, 21), NOW)
    assert store.calls == ["expire_stale", "insert"]
    stored = store.rows[0]
    assert (stored.id, stored.status, stored.owner_id) == (claim_id, ClaimStatus.ACTIVE, OWNER)


@pytest.mark.parametrize("kind", [ClaimKind.TEMPORARY_HOLD, ClaimKind.SOFT_LOCK])
@pytest.mark.parametrize(
    ("now", "taken"),
    [
        (at(12, 59, 59), True),  # AC-08 / AC-13: still valid one second before expiry
        (at(13), False),  # at the expiry the old claim no longer blocks
        (at(13, 0, 1), False),
    ],
)
def test_an_elapsed_hold_or_soft_lock_is_expired_before_the_new_claim(
    locked: ClaimService, store: FakeClaimStore, kind: ClaimKind, now: datetime, taken: bool
) -> None:
    old = store.add(
        court_id=1,
        owner_id=OTHER,
        start=at(19),
        end=at(20),
        kind=kind,
        status=ClaimStatus.ACTIVE,
        expires_at=at(13),
    )
    new = replace(hold(19, 20), created_at=now, expires_at=at(14))
    if taken:
        with pytest.raises(IntervalTaken):
            locked.place(new, now)
        assert old.status is ClaimStatus.ACTIVE  # the valid claim is left untouched
    else:
        locked.place(new, now)
        assert old.status is ClaimStatus.EXPIRED


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        (hold(19, 20, court_id=3), ("court_id", "court_suspended")),  # FR-25, AC-19
        (
            # A well-formed claim (created 08:00, expiring at its 09:00 start), but the slot is
            # in the past at 10:00.
            NewClaim(
                court_id=1,
                owner_id=OWNER,
                interval=CourtInterval(1, at(9), at(10)),
                kind=ClaimKind.TEMPORARY_HOLD,
                created_at=at(8),
                expires_at=at(9),
            ),
            ("start", "in_past"),
        ),
    ],
)
def test_place_rechecks_the_interval_even_without_check_interval(
    locked: ClaimService, store: FakeClaimStore, claim: NewClaim, expected: tuple
) -> None:
    with pytest.raises(InvalidInput) as error:
        locked.place(claim, NOW)
    assert field_codes(error) == [expected]
    assert store.calls == []  # nothing was expired or written


def test_a_booking_always_blocks_and_is_never_expired(
    locked: ClaimService, store: FakeClaimStore
) -> None:
    booking = store.add(
        court_id=1,
        owner_id=OTHER,
        start=at(18),
        end=at(20),
        kind=ClaimKind.BOOKING,
        status=ClaimStatus.ACTIVE,
        expires_at=None,
    )
    with pytest.raises(IntervalTaken) as error:
        locked.place(hold(19, 21), NOW)  # partial overlap (AC-12b)
    assert error.value.code == "interval_taken"
    assert booking.status is ClaimStatus.ACTIVE
    assert len(store.rows) == 1  # nothing was written


def test_a_canceled_booking_no_longer_blocks(locked: ClaimService, store: FakeClaimStore) -> None:
    store.add(
        court_id=1,
        owner_id=OTHER,
        start=at(19),
        end=at(20),
        kind=ClaimKind.BOOKING,
        status=ClaimStatus.CANCELED,
        expires_at=None,
    )
    locked.place(hold(19, 20), NOW)
    assert [row.status for row in store.rows] == [ClaimStatus.CANCELED, ClaimStatus.ACTIVE]


def test_adjacent_intervals_and_other_courts_do_not_conflict(
    locked: ClaimService, store: FakeClaimStore
) -> None:
    locked.place(hold(18, 19), NOW)
    locked.place(hold(19, 20), NOW)  # [18, 19) and [19, 20) only touch (BR-03)
    locked.place(hold(18, 20, court_id=2), NOW)
    assert len(store.rows) == 3


def test_only_claims_on_the_requested_interval_are_expired(
    locked: ClaimService, store: FakeClaimStore
) -> None:
    elsewhere = store.add(
        court_id=1,
        owner_id=OTHER,
        start=at(15),
        end=at(16),
        kind=ClaimKind.TEMPORARY_HOLD,
        status=ClaimStatus.ACTIVE,
        expires_at=at(9),
    )
    other_court = store.add(
        court_id=2,
        owner_id=OTHER,
        start=at(19),
        end=at(20),
        kind=ClaimKind.SOFT_LOCK,
        status=ClaimStatus.ACTIVE,
        expires_at=at(9),
    )
    locked.place(hold(19, 20), NOW)
    assert elsewhere.status is ClaimStatus.ACTIVE
    assert other_court.status is ClaimStatus.ACTIVE
