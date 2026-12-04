"""ScheduleService with in-memory fakes (UC-04; FR-07-FR-09; NFR-07)."""

from datetime import UTC, date, datetime

import pytest

from app.core.clock import FrozenClock
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.errors import NotFound
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.schedule import CourtOccupancy, SlotStatus
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court
from app.services.schedule_service import ScheduleService
from tests.unit.fakes import FakeClaims, FakeCourts, FakeVenues
from tests.unit.test_schedule_rules import VENUE, at

COURTS = [
    Court(1, "Court 1", "Wooden floor", CourtStatus.ACTIVE),
    Court(2, "Court 2", None, CourtStatus.SUSPENDED),
]


def make_service(clock: FrozenClock, claims: FakeClaims | None = None, venue=VENUE):
    return ScheduleService(
        FakeVenues(venue), FakeCourts(COURTS), claims or FakeClaims(), clock, DEFAULT_POLICY
    )


def test_default_date_is_the_venue_date_not_the_utc_date() -> None:
    # 23:30 UTC on 08/12 is 06:30 on 09/12 in Ho Chi Minh City (CI runners stay on UTC).
    clock = FrozenClock(datetime(2026, 12, 8, 23, 30, tzinfo=UTC))
    claims = FakeClaims()
    result = make_service(clock, claims).get_public_schedule()

    assert result.day == date(2026, 12, 9)
    court_ids, start, end = claims.queries[0]
    assert court_ids == [1, 2]
    assert start == datetime(2026, 12, 9, 5, tzinfo=BUSINESS_TZ)
    assert end == datetime(2026, 12, 9, 22, tzinfo=BUSINESS_TZ)


def test_one_court_or_every_court(frozen_clock: FrozenClock) -> None:
    service = make_service(frozen_clock)
    assert [s.court.id for s in service.get_public_schedule(date(2026, 12, 8), 1).courts] == [1]
    assert [s.court.id for s in service.get_public_schedule(date(2026, 12, 8)).courts] == [1, 2]


def test_schedule_labels_claims_with_the_server_time(frozen_clock: FrozenClock) -> None:
    frozen_clock.set(at(12, 59, 59))
    hold = CourtOccupancy(1, ClaimKind.TEMPORARY_HOLD, ClaimStatus.ACTIVE, at(19), at(20), at(13))
    service = make_service(frozen_clock, FakeClaims([hold]))

    def slot_19() -> SlotStatus:
        court = service.get_public_schedule(date(2026, 12, 8), 1).courts[0]
        return next(s.status for s in court.slots if s.start == at(19))

    assert slot_19() is SlotStatus.HELD
    frozen_clock.set(at(13))
    assert slot_19() is SlotStatus.AVAILABLE  # AC-08


def test_a_suspended_court_has_no_available_slot(frozen_clock: FrozenClock) -> None:
    schedule = make_service(frozen_clock).get_public_schedule(date(2026, 12, 8), 2).courts[0]
    assert schedule.available_count == 0


def test_unknown_court_and_missing_venue_are_not_found(frozen_clock: FrozenClock) -> None:
    with pytest.raises(NotFound):
        make_service(frozen_clock).get_public_schedule(date(2026, 12, 8), 99)
    with pytest.raises(NotFound):
        make_service(frozen_clock).get_court(99)
    with pytest.raises(NotFound):
        make_service(frozen_clock, venue=None).get_venue()


def test_courts_and_venue_are_listed(frozen_clock: FrozenClock) -> None:
    service = make_service(frozen_clock)
    assert [c.name for c in service.list_courts()] == ["Court 1", "Court 2"]
    assert service.get_court(1).description == "Wooden floor"
    assert service.get_venue().base_price == 120_000
    assert service.slot_length.total_seconds() == 3600


def test_no_courts_means_no_claim_query(frozen_clock: FrozenClock) -> None:
    claims = FakeClaims()
    service = ScheduleService(
        FakeVenues(VENUE), FakeCourts([]), claims, frozen_clock, DEFAULT_POLICY
    )
    assert service.get_public_schedule(date(2026, 12, 8)).courts == ()
    assert claims.queries == []
