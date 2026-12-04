"""Slots, prices, interval bounds and slot labels (BR-03, BR-05, FR-09; AC-08, AC-09, AC-11,
AC-13, AC-18, AC-19). Times are written in Asia/Ho_Chi_Minh; CI runners stay on UTC.
"""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.interval import CourtInterval, IntervalPolicy, IntervalProblem, day_slots
from app.domain.pricing import PricePolicy
from app.domain.schedule import (
    CourtOccupancy,
    HeldKind,
    SlotStatus,
    UnavailableReason,
    build_court_schedule,
    label_slot,
)
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court, PriceRule, VenueConfig

HOUR = timedelta(minutes=60)  # Δ
DAY = date(2026, 12, 8)
VENUE = VenueConfig(
    name="Padminton",
    address="123 Sample Street",
    opening_time=time(5),
    closing_time=time(22),
    base_price=120_000,
    price_rules=(PriceRule(17 * 60, 21 * 60, 150_000),),
)
COURT = Court(id=1, name="Court 1", description=None, status=CourtStatus.ACTIVE)
SUSPENDED = Court(id=1, name="Court 1", description=None, status=CourtStatus.SUSPENDED)


def at(hour: int, minute: int = 0, second: int = 0, day: date = DAY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, second, tzinfo=BUSINESS_TZ)


def claim(
    kind: ClaimKind,
    start: int,
    end: int,
    *,
    expires: datetime | None = None,
    status: ClaimStatus = ClaimStatus.ACTIVE,
    court_id: int = 1,
) -> CourtOccupancy:
    return CourtOccupancy(court_id, kind, status, at(start), at(end), expires)


def label(start_hour: int, occupancies: list[CourtOccupancy], now: datetime, court=COURT):
    return label_slot(at(start_hour), at(start_hour + 1), court.status, occupancies, now)


# --- slots and prices ----------------------------------------------------------------------


def test_a_day_has_17_hourly_slots_from_opening_to_closing() -> None:
    # AC-18: 05:00-22:00 gives 17 slots of 60 minutes.
    slots = day_slots(DAY, VENUE, HOUR)
    assert len(slots) == 17
    assert slots[0] == (at(5), at(6))
    assert slots[-1] == (at(21), at(22))
    assert all(start.utcoffset() == timedelta(hours=7) for start, _ in slots)


@pytest.mark.parametrize(
    ("hour", "price"), [(16, 120_000), (17, 150_000), (20, 150_000), (21, 120_000), (5, 120_000)]
)
def test_peak_price_applies_from_17_00_to_21_00(hour: int, price: int) -> None:
    assert PricePolicy(HOUR).slot_price(at(hour), VENUE) == price


def test_price_is_taken_in_venue_time_even_for_a_utc_instant() -> None:
    assert PricePolicy(HOUR).slot_price(datetime(2026, 12, 8, 10, tzinfo=UTC), VENUE) == 150_000


def test_quote_sums_the_slot_prices_without_the_headcount() -> None:
    # AC-09: 16:00-18:00 = 120,000 + 150,000.
    quote = PricePolicy(HOUR).quote(CourtInterval(1, at(16), at(18)), VENUE)
    assert quote.slot_prices == (120_000, 150_000)
    assert quote.total == 270_000


def test_a_day_has_four_peak_slots_and_thirteen_base_slots() -> None:
    # AC-18
    schedule = build_court_schedule(COURT, DAY, VENUE, [], at(4), HOUR)
    prices = [slot.price for slot in schedule.slots]
    assert prices.count(150_000) == 4 and prices.count(120_000) == 13


# --- interval bounds (BR-03, AC-11) --------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "end", "court", "expected"),
    [
        (at(18), at(20), COURT, None),
        (at(21), at(22), COURT, None),  # the last slot
        (at(18, 30), at(19, 30), COURT, IntervalProblem.NOT_WHOLE_SLOTS),
        (at(18), at(18, 30), COURT, IntervalProblem.NOT_WHOLE_SLOTS),
        (at(4), at(6), COURT, IntervalProblem.OUTSIDE_OPERATING_HOURS),  # AC-11b
        (at(21), at(23), COURT, IntervalProblem.OUTSIDE_OPERATING_HOURS),
        (at(21), at(5, day=date(2026, 12, 9)), COURT, IntervalProblem.OUTSIDE_OPERATING_HOURS),
        (at(9), at(10), COURT, IntervalProblem.IN_PAST),  # AC-11a
        (at(10), at(11), COURT, IntervalProblem.IN_PAST),  # start == now is not later than now
        (at(18), at(19), SUSPENDED, IntervalProblem.COURT_SUSPENDED),  # AC-11c
        (at(9), at(10), SUSPENDED, IntervalProblem.IN_PAST),
    ],
)
def test_interval_bounds(start, end, court, expected) -> None:
    policy = IntervalPolicy(HOUR)
    assert policy.check_bounds(CourtInterval(1, start, end), court, VENUE, at(10)) == expected


def test_interval_instants_must_be_aware_and_ordered() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        CourtInterval(1, datetime(2026, 12, 8, 18), at(19))  # noqa: DTZ001
    with pytest.raises(ValueError, match="after it starts"):
        CourtInterval(1, at(19), at(19))


def test_adjacent_intervals_do_not_overlap() -> None:
    interval = CourtInterval(1, at(18), at(19))
    assert not interval.overlaps(at(19), at(20))
    assert not interval.overlaps(at(17), at(18))
    assert interval.overlaps(at(18), at(20))


# --- slot labels (FR-09) -------------------------------------------------------------------


def test_each_kind_of_claim_gives_its_label() -> None:
    now = at(10)
    booking = claim(ClaimKind.BOOKING, 20, 21)
    hold = claim(ClaimKind.TEMPORARY_HOLD, 18, 19, expires=at(12))
    lock = claim(ClaimKind.SOFT_LOCK, 19, 20, expires=at(10, 15))
    claims = [booking, hold, lock]
    assert label(20, claims, now) == (SlotStatus.BOOKED, None, None)
    assert label(18, claims, now) == (SlotStatus.HELD, HeldKind.RECRUITMENT_HOLD, None)
    assert label(19, claims, now) == (SlotStatus.HELD, HeldKind.SOFT_LOCK, None)
    assert label(11, claims, now) == (SlotStatus.AVAILABLE, None, None)


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (ClaimStatus.CANCELED, ClaimKind.BOOKING),
        (ClaimStatus.EXPIRED, ClaimKind.TEMPORARY_HOLD),
        (ClaimStatus.RELEASED, ClaimKind.SOFT_LOCK),
        (ClaimStatus.EXPIRED, ClaimKind.SOFT_LOCK),
    ],
)
def test_inactive_claims_do_not_block(status, kind) -> None:
    expires = None if kind is ClaimKind.BOOKING else at(12)
    stored = claim(kind, 18, 19, expires=expires, status=status)
    assert label(18, [stored], at(10)) == (SlotStatus.AVAILABLE, None, None)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (at(12, 59, 59), SlotStatus.HELD),  # AC-08: first view
        (at(13), SlotStatus.AVAILABLE),  # AC-08: at the deadline, no background job
        (at(13, 0, 1), SlotStatus.AVAILABLE),
    ],
)
def test_a_hold_stops_blocking_exactly_at_its_deadline(now, expected) -> None:
    hold = claim(ClaimKind.TEMPORARY_HOLD, 19, 20, expires=at(13))
    assert label(19, [hold], now)[0] is expected


@pytest.mark.parametrize(
    ("now", "expected"),
    [(at(10, 14, 59), SlotStatus.HELD), (at(10, 15), SlotStatus.AVAILABLE)],  # AC-13
)
def test_a_soft_lock_stops_blocking_exactly_at_its_deadline(now, expected) -> None:
    lock = claim(ClaimKind.SOFT_LOCK, 18, 19, expires=at(10, 15))
    assert label(18, [lock], now)[0] is expected


def test_past_slots_are_unavailable_unless_booked() -> None:
    now = at(10)
    assert label(9, [], now) == (SlotStatus.UNAVAILABLE, None, UnavailableReason.PAST)
    assert label(10, [], now) == (SlotStatus.UNAVAILABLE, None, UnavailableReason.PAST)
    assert label(9, [claim(ClaimKind.BOOKING, 9, 10)], now)[0] is SlotStatus.BOOKED
    assert label(10, [], at(9, 59, 59))[0] is SlotStatus.AVAILABLE


def test_a_suspended_court_keeps_its_claims_and_blocks_free_slots() -> None:
    # AC-19: existing booking and hold keep their labels; free future slots are Unavailable.
    claims = [
        claim(ClaimKind.BOOKING, 18, 19),
        claim(ClaimKind.TEMPORARY_HOLD, 20, 21, expires=at(14)),
    ]
    now = at(10)
    assert label(18, claims, now, SUSPENDED)[0] is SlotStatus.BOOKED
    assert label(20, claims, now, SUSPENDED)[0] is SlotStatus.HELD
    assert label(19, claims, now, SUSPENDED) == (
        SlotStatus.UNAVAILABLE,
        None,
        UnavailableReason.SUSPENDED,
    )
    assert label(9, claims, now, SUSPENDED)[2] is UnavailableReason.PAST


def test_a_multi_slot_claim_labels_every_slot_it_covers() -> None:
    hold = claim(ClaimKind.TEMPORARY_HOLD, 19, 21, expires=at(13))
    schedule = build_court_schedule(COURT, DAY, VENUE, [hold], at(10), HOUR)
    by_hour = {slot.start.hour: slot.status for slot in schedule.slots}
    assert by_hour[19] is SlotStatus.HELD and by_hour[20] is SlotStatus.HELD
    assert by_hour[18] is SlotStatus.AVAILABLE and by_hour[21] is SlotStatus.AVAILABLE


def test_claims_of_another_court_are_ignored_and_free_slots_are_counted() -> None:
    other = claim(ClaimKind.BOOKING, 18, 19, court_id=2)
    schedule = build_court_schedule(COURT, DAY, VENUE, [other], at(10), HOUR)
    # 05:00-10:00 are past (6 slots, 10:00 included), 11:00-21:00 are free (11 slots).
    assert schedule.available_count == 11
