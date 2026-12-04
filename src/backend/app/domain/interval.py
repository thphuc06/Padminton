"""Court intervals and their slots (BR-03; PA3 types CourtInterval and IntervalPolicy).

A court interval is one or more consecutive slots of length Δ on the same court and local day,
entirely within operating hours, on an Active court, starting later than server time.
Intervals are half-open [start, end): 18:00-19:00 and 19:00-20:00 do not overlap.

IntervalPolicy.check_bounds covers these conditions. Whether another claim overlaps is decided
in the database (ex_court_claims_no_overlap, ADR-003) inside the writing transaction.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court, VenueConfig

Slot = tuple[datetime, datetime]


def _require_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("court interval instants must be timezone-aware")
    return value


@dataclass(frozen=True)
class CourtInterval:
    court_id: int
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        _require_aware(self.start)
        _require_aware(self.end)
        if self.start >= self.end:
            raise ValueError("a court interval must end after it starts")

    def overlaps(self, start: datetime, end: datetime) -> bool:
        """Half-open overlap: touching intervals do not overlap (BR-03)."""
        return self.start < end and start < self.end


def operating_window(day: date, venue: VenueConfig) -> Slot:
    """Opening and closing instants of a local day (Asia/Ho_Chi_Minh, BR-02)."""
    opening = datetime.combine(day, venue.opening_time, tzinfo=BUSINESS_TZ)
    closing = datetime.combine(day, venue.closing_time, tzinfo=BUSINESS_TZ)
    return opening, closing


def day_slots(day: date, venue: VenueConfig, slot_length: timedelta) -> list[Slot]:
    """The consecutive Δ slots of a day within operating hours (FR-23)."""
    opening, closing = operating_window(day, venue)
    slots: list[Slot] = []
    start = opening
    while start + slot_length <= closing:
        slots.append((start, start + slot_length))
        start += slot_length
    return slots


class IntervalProblem(StrEnum):
    """Why an interval cannot receive a new occupancy right (stable API codes)."""

    NOT_WHOLE_SLOTS = "not_whole_slots"
    OUTSIDE_OPERATING_HOURS = "outside_operating_hours"
    IN_PAST = "in_past"
    COURT_SUSPENDED = "court_suspended"


class IntervalPolicy:
    def __init__(self, slot_length: timedelta) -> None:
        self._slot_length = slot_length

    def check_bounds(
        self, interval: CourtInterval, court: Court, venue: VenueConfig, now: datetime
    ) -> IntervalProblem | None:
        """The first BR-03 / BR-14 condition the interval breaks, or None.

        Order: shape, operating hours (same local day), past (start must be later than now),
        court status. A protected F09 conversion skips the court-status check (BR-15); that
        decision belongs to the caller.
        """
        start = interval.start.astimezone(BUSINESS_TZ)
        end = interval.end.astimezone(BUSINESS_TZ)
        opening, closing = operating_window(start.date(), venue)

        if (start - opening) % self._slot_length or (end - start) % self._slot_length:
            return IntervalProblem.NOT_WHOLE_SLOTS
        if start < opening or end > closing:
            return IntervalProblem.OUTSIDE_OPERATING_HOURS
        if start <= _require_aware(now):
            return IntervalProblem.IN_PAST
        if not court.accepts_new_claim:
            return IntervalProblem.COURT_SUSPENDED
        return None
