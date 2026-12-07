"""F09 hold conversion rules in BookingService (UC-15; FR-47-FR-49; BR-15, BR-18; PA4 DT-3).

The repositories are mocks: these tests check the order of the DT-3 rules, the lock order and
that a rejection writes nothing. The SQL is covered by
tests/integration/test_hold_conversion_api.py.
"""

from dataclasses import replace
from unittest.mock import Mock, call
from uuid import uuid4

import pytest

from app.core.clock import FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.booking import Booking, BookingSource
from app.domain.enums import ClaimKind, ClaimStatus, Role
from app.domain.errors import (
    Forbidden,
    HoldConverted,
    HoldExpired,
    InvalidInput,
    NotFound,
    PriceChanged,
)
from app.domain.policy_parameters import DEFAULT_POLICY
from app.services.booking_service import BookingService
from app.services.ports import (
    BookingRepository,
    ClaimStore,
    CourtRepository,
    PostRepository,
    UnitOfWork,
)
from tests.unit.fakes import FakeVenues
from tests.unit.test_recruitment_rules import make_post
from tests.unit.test_schedule_rules import VENUE, at

HOLD = make_post(q=2)  # Court 2, 19:00-21:00, deadline 13:00, h = 4, q = 2: p >= 6
TOTAL = 300_000  # two peak slots of VND 150,000


def booking_of(post_claim_id: int, status: ClaimStatus = ClaimStatus.ACTIVE) -> Booking:
    return Booking(
        post_claim_id,
        2,
        "Court 2",
        at(19),
        at(21),
        6,
        TOTAL,
        status,
        uuid4(),
        BookingSource.WEB,
        at(10),
        None,
        None,
        1,
        None,
        None,
        "Lan Anh",
        None,
    )


@pytest.fixture
def flow():
    clock = FrozenClock(at(10, 30))  # PA4 TC-63: server time 10:30:00 on date D
    host = Actor(HOLD.host_id, Role.PLAYER)
    posts = Mock(spec=PostRepository)
    posts.get.return_value = HOLD
    uow = Mock(spec=UnitOfWork)
    uow.lock_post.return_value = True
    store = Mock(spec=ClaimStore)
    store.convert_to_booking.return_value = True
    bookings = Mock(spec=BookingRepository)
    bookings.confirm_conversion.return_value = booking_of(HOLD.claim.id)
    bookings.get_booking.return_value = booking_of(HOLD.claim.id)
    service = BookingService(
        bookings,
        Mock(),  # ClaimService: F09 never runs UC-14's court checks (AC-45e)
        store,
        Mock(spec=CourtRepository),
        FakeVenues(VENUE),
        posts,
        uow,
        AccessPolicy(),
        clock,
        DEFAULT_POLICY,
    )
    return service, host, posts, uow, store, bookings, clock


def convert(service: BookingService, actor: Actor, **change: object):
    values = {
        "court_id": 2,
        "start": at(19),
        "end": at(21),
        "headcount": 6,
        "accepted_total": TOTAL,
        **change,
    }
    return service.convert_hold(actor, 1, **values)  # type: ignore[arg-type]


def assert_nothing_written(store: Mock, bookings: Mock) -> None:
    store.convert_to_booking.assert_not_called()
    bookings.confirm_conversion.assert_not_called()


# --- UC-15 step 1: the quote -------------------------------------------------------------------


def test_the_quote_prefills_p_as_h_plus_q(flow):
    service, host, *_ = flow
    quote = service.hold_quote(host, 1)
    assert (quote.min_headcount, quote.price.total, quote.court_name) == (6, TOTAL, "Court 2")
    assert (quote.expires_at, quote.cancellation_deadline) == (at(13), at(13))


@pytest.mark.parametrize(
    ("post", "error"),
    [
        (
            replace(HOLD, claim=replace(HOLD.claim, kind=ClaimKind.BOOKING, expires_at=None)),
            HoldConverted,
        ),
        (replace(HOLD, claim=replace(HOLD.claim, status=ClaimStatus.EXPIRED)), HoldExpired),
    ],
)
def test_there_is_no_quote_without_a_valid_hold(flow, post, error):
    service, host, posts, *_ = flow
    posts.get.return_value = post
    with pytest.raises(error):
        service.hold_quote(host, 1)


def test_only_the_host_reads_the_quote(flow):
    service, _, posts, *_ = flow
    with pytest.raises(Forbidden):
        service.hold_quote(Actor(uuid4(), Role.PLAYER), 1)
    with pytest.raises(Forbidden):
        service.hold_quote(Actor(HOLD.host_id, Role.ADMIN), 1)
    posts.get.return_value = None
    with pytest.raises(NotFound):
        service.hold_quote(Actor(HOLD.host_id, Role.PLAYER), 1)


# --- DT-3 R1 and R2: conversion ---------------------------------------------------------------


def test_r1_converts_the_hold_in_place_under_venue_then_post_lock(flow):
    service, host, _, uow, store, bookings, _ = flow
    booking, created = convert(service, host)
    assert created is True and booking.id == HOLD.claim.id
    # PA3 Section 4.2.6: Venue (share) before Post.
    assert uow.mock_calls[:2] == [call.lock_venue("share"), call.lock_post(1)]
    store.convert_to_booking.assert_called_once_with(
        HOLD.claim.id, ClaimKind.TEMPORARY_HOLD, at(10, 30)
    )
    bookings.confirm_conversion.assert_called_once_with(HOLD.claim.id, 6, TOTAL, at(10, 30))
    # FR-48: no soft lock, no new claim.
    store.insert.assert_not_called()
    bookings.add_lock.assert_not_called()


def test_r2_does_not_consult_the_court_status(flow):
    # AC-45e: a court suspended after the hold was created does not block the conversion.
    service, host, *_ = flow
    _, created = convert(service, host)
    assert created is True
    service._claims.check_interval.assert_not_called()
    service._courts.get_court.assert_not_called()


# --- DT-3 R3-R8: rejections that change nothing ------------------------------------------------


def test_r3_another_player_or_an_administrator_is_forbidden(flow):
    service, _, _, _, store, bookings, _ = flow
    for actor in (Actor(uuid4(), Role.PLAYER), Actor(HOLD.host_id, Role.ADMIN)):
        with pytest.raises(Forbidden):
            convert(service, actor)
    assert_nothing_written(store, bookings)


def test_an_unknown_post_is_not_found(flow):
    service, host, _, uow, store, bookings, _ = flow
    uow.lock_post.return_value = False
    with pytest.raises(NotFound):
        convert(service, host)
    assert_nothing_written(store, bookings)


def test_r4_a_converted_hold_returns_the_existing_booking_without_other_checks(flow):
    # AC-46: checked before the deadline, so a retry after it still returns the booking.
    service, host, posts, _, store, bookings, clock = flow
    posts.get.return_value = replace(
        HOLD, claim=replace(HOLD.claim, kind=ClaimKind.BOOKING, expires_at=None)
    )
    clock.set(at(14))
    booking, created = convert(service, host, headcount=1, accepted_total=1)
    assert created is False and booking.id == HOLD.claim.id
    bookings.get_booking.assert_called_once_with(HOLD.claim.id)
    assert_nothing_written(store, bookings)


@pytest.mark.parametrize(
    ("now", "status"),
    [(at(13), ClaimStatus.ACTIVE), (at(12), ClaimStatus.EXPIRED), (at(12), ClaimStatus.CANCELED)],
)
def test_r5_an_expired_hold_is_rejected(flow, now, status):
    # AC-47: at 13:00:00 the hold no longer counts (BR-08).
    service, host, posts, _, store, bookings, clock = flow
    posts.get.return_value = replace(HOLD, claim=replace(HOLD.claim, status=status))
    clock.set(now)
    with pytest.raises(HoldExpired):
        convert(service, host)
    assert_nothing_written(store, bookings)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"court_id": 3}, "court_id"),
        ({"end": at(20), "accepted_total": 150_000}, "start"),  # TC-63 run 2
        ({"start": at(18)}, "start"),
    ],
)
def test_r6_the_exact_court_and_interval_are_required(flow, change, field):
    service, host, _, _, store, bookings, _ = flow
    with pytest.raises(InvalidInput) as error:
        convert(service, host, **change)
    assert [(f.field, f.code) for f in error.value.fields] == [(field, "not_hold_interval")]
    assert_nothing_written(store, bookings)


@pytest.mark.parametrize(
    ("headcount", "code"),
    [(5, "below_planned"), (0, "below_planned"), (True, "below_planned"), (32_768, "out_of_range")],
)
def test_r7_the_headcount_is_at_least_h_plus_q(flow, headcount, code):
    # TC-63 run 3, BR-18.
    service, host, _, _, store, bookings, _ = flow
    with pytest.raises(InvalidInput) as error:
        convert(service, host, headcount=headcount)
    assert [(f.field, f.code) for f in error.value.fields] == [("headcount", code)]
    assert_nothing_written(store, bookings)


def test_r8_a_changed_price_returns_the_new_quote(flow):
    # AC-48: the host accepted VND 280,000 but the current total is VND 300,000.
    service, host, _, _, store, bookings, _ = flow
    with pytest.raises(PriceChanged) as error:
        convert(service, host, accepted_total=280_000)
    assert error.value.quote.total == TOTAL
    assert_nothing_written(store, bookings)


def test_a_hold_expiring_during_the_conversion_is_rejected(flow):
    # The conditional update re-checks the deadline in SQL (convert_to_booking returns False).
    service, host, _, _, store, bookings, _ = flow
    store.convert_to_booking.return_value = False
    with pytest.raises(HoldExpired):
        convert(service, host)
    bookings.confirm_conversion.assert_not_called()
