"""Business rules of UC-05/UC-14 that run independently of PostgreSQL."""

from contextlib import nullcontext
from datetime import datetime, time
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.core.clock import BUSINESS_TZ, FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.booking import LockOperation, SoftLock
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus, Role
from app.domain.errors import InvalidInput, LockExpired
from app.domain.interval import CourtInterval
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.venue import Court, VenueConfig
from app.services.booking_service import BookingService
from app.services.claim_service import ClaimService
from app.services.ports import BookingRepository, ClaimStore, PostRepository, UnitOfWork
from tests.unit.fakes import FakeCourts, FakeVenues


@pytest.fixture
def booking_flow():
    start = datetime(2026, 12, 8, 18, tzinfo=BUSINESS_TZ)
    interval = CourtInterval(1, start, start.replace(hour=19))
    clock = FrozenClock(start.replace(hour=17, minute=55))
    bookings = Mock(spec=BookingRepository)
    bookings.find_lock.return_value = None
    store = Mock(spec=ClaimStore)
    store.insert.return_value = 1
    courts = FakeCourts([Court(1, "Court 1", None, CourtStatus.ACTIVE)])
    venues = FakeVenues(VenueConfig("Padminton", "VN", time(5), time(22), 120000))
    uow = Mock(spec=UnitOfWork)
    uow.venue_locked = True
    uow.savepoint.side_effect = nullcontext
    parameters = DEFAULT_POLICY
    service = BookingService(
        bookings,
        ClaimService(venues, courts, store, uow, parameters),
        store,
        courts,
        venues,
        Mock(spec=PostRepository),
        uow,
        AccessPolicy(),
        clock,
        parameters,
    )
    return service, bookings, store, clock, Actor(uuid4(), Role.PLAYER), uuid4(), interval, courts


def test_br20_lock_deadline_is_capped_at_start(booking_flow):
    service, bookings, _, clock, actor, operation, interval, _ = booking_flow
    quote = service.start_direct(actor, operation, interval.court_id, interval.start, interval.end)
    assert quote.expires_at == interval.start
    bookings.find_lock.return_value = SoftLock(
        quote.lock_id,
        operation,
        LockOperation.DIRECT,
        actor.account_id,
        interval,
        ClaimKind.SOFT_LOCK,
        ClaimStatus.ACTIVE,
        quote.expires_at,
    )
    clock.set(interval.start)
    with pytest.raises(LockExpired):
        service.confirm_direct(actor, operation, quote.lock_id, 1, quote.price.total)
    bookings.confirm.assert_not_called()


def test_uc14_rechecks_a_suspended_court_even_with_owned_soft_lock(booking_flow):
    service, bookings, store, _, actor, operation, interval, courts = booking_flow
    courts.courts[0] = Court(1, "Court 1", None, CourtStatus.SUSPENDED)
    bookings.find_lock.return_value = SoftLock(
        7,
        operation,
        LockOperation.DIRECT,
        actor.account_id,
        interval,
        ClaimKind.SOFT_LOCK,
        ClaimStatus.ACTIVE,
        interval.start,
    )
    with pytest.raises(InvalidInput) as rejected:
        service.confirm_direct(actor, operation, 7, 9, 120000)
    assert rejected.value.fields[0].code == "court_suspended"
    store.convert_to_booking.assert_not_called()
    bookings.confirm.assert_not_called()
