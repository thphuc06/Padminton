"""Business rules of UC-05/UC-14 that run independently of PostgreSQL."""

from datetime import datetime, time
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.core.clock import BUSINESS_TZ, FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.booking import LockOperation, SoftLock
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus, Role
from app.domain.errors import Conflict, LockExpired
from app.domain.interval import CourtInterval, IntervalPolicy
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.venue import Court, VenueConfig
from app.services.booking_service import BookingService
from app.services.interval_validation import IntervalValidator
from app.services.ports import BookingRepository, ClaimAvailability, VenueShareLock
from tests.unit.fakes import FakeCourts, FakeVenues


@pytest.fixture
def booking_flow():
    start = datetime(2026, 12, 8, 18, tzinfo=BUSINESS_TZ)
    interval = CourtInterval(1, start, start.replace(hour=19))
    clock = FrozenClock(start.replace(hour=17, minute=55))
    bookings = Mock(spec=BookingRepository)
    bookings.find_lock.return_value = None
    bookings.create_direct_lock.return_value = 1
    claims = Mock(spec=ClaimAvailability)
    claims.has_overlap.return_value = False
    parameters = DEFAULT_POLICY
    service = BookingService(
        bookings,
        claims,
        FakeCourts([Court(1, "Court 1", None, CourtStatus.ACTIVE)]),
        FakeVenues(VenueConfig("Padminton", "VN", time(5), time(22), 120000)),
        IntervalValidator(IntervalPolicy(parameters.slot_length), claims),
        Mock(spec=VenueShareLock),
        AccessPolicy(),
        clock,
        parameters,
    )
    return service, bookings, claims, clock, Actor(uuid4(), Role.PLAYER), uuid4(), interval


def test_br20_lock_deadline_is_capped_at_start(booking_flow):
    service, bookings, _, clock, actor, operation, interval = booking_flow
    quote = service.start_direct(actor, operation, interval)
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


def test_uc14_rejects_another_claim_even_with_owned_soft_lock(booking_flow):
    service, bookings, claims, clock, actor, operation, interval = booking_flow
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
    claims.has_overlap.return_value = True
    with pytest.raises(Conflict):
        service.confirm_direct(actor, operation, 7, 9, 120000)
    claims.has_overlap.assert_called_once_with(interval, clock.now(), excluding=7)
    bookings.confirm.assert_not_called()
