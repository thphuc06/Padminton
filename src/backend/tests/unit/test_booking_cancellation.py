"""BR-06 boundary and replay behavior without a database."""

from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from app.domain.actor import Actor
from app.domain.booking import Booking, BookingSource
from app.domain.enums import ClaimStatus, Role
from app.domain.errors import CancellationDeadlinePassed, Forbidden
from tests.unit.test_booking_service import booking_flow as booking_flow


@pytest.fixture
def cancel_flow(booking_flow):
    service, repo, _, clock, actor, _, interval, _ = booking_flow
    deadline = interval.start - timedelta(hours=6)
    record = Booking(
        id=42,
        court_id=interval.court_id,
        court_name="Court 1",
        start=interval.start,
        end=interval.end,
        headcount=4,
        total_price=120000,
        status=ClaimStatus.ACTIVE,
        owner_id=actor.account_id,
        source=BookingSource.WEB,
        confirmed_at=deadline,
        canceled_at=None,
        canceled_by=None,
        post_id=None,
        customer_name=None,
        customer_contact=None,
        entered_by_name="Player A",
        canceled_by_name=None,
    )
    return service, repo, clock, actor, deadline, record


def test_deadline_is_inclusive_and_replay_keeps_original_time(cancel_flow):
    service, repo, clock, actor, deadline, booking = cancel_flow
    canceled = replace(
        booking, status=ClaimStatus.CANCELED, canceled_at=deadline, canceled_by=actor.account_id
    )
    repo.get_booking.side_effect = [booking, booking, canceled, canceled, canceled]
    clock.set(deadline)
    assert service.cancel_booking(actor, booking.id) == canceled
    clock.advance(timedelta(seconds=1))
    assert service.cancel_booking(actor, booking.id) == canceled
    repo.cancel.assert_called_once_with(booking.id, actor.account_id, deadline)


def test_late_first_cancellation_and_unauthorized_replay_do_not_write(cancel_flow):
    service, repo, clock, actor, deadline, booking = cancel_flow
    repo.get_booking.return_value = booking
    clock.set(deadline + timedelta(seconds=1))
    with pytest.raises(CancellationDeadlinePassed):
        service.cancel_booking(actor, booking.id)
    repo.get_booking.return_value = replace(booking, status=ClaimStatus.CANCELED)
    with pytest.raises(Forbidden):
        service.cancel_booking(Actor(uuid4(), Role.PLAYER), booking.id)
    repo.cancel.assert_not_called()
