"""The public daily schedule of a court (FR-08, FR-09; UC-04; PA3 Section 5.2.5 "Slot label").

Every slot gets exactly one label, in this order of precedence:
1. BOOKED      a Confirmed booking (web or external) covers it;
2. HELD        a valid recruitment hold or soft lock covers it, with its kind;
3. UNAVAILABLE the unoccupied slot is in the past (start <= server time) or the court is
               Suspended (outside operating hours there is no slot at all);
4. AVAILABLE   otherwise.

Holds and soft locks are valid only while server time < expires_at; an expired one stops
blocking at once, without a background job (ADR-004, AC-08, AC-13). CourtOccupancy carries no
owner, customer or contact data, so a public schedule cannot disclose them (BR-16, NFR-15).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum

from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.interval import day_slots
from app.domain.pricing import PricePolicy
from app.domain.venue import Court, VenueConfig


class SlotStatus(StrEnum):
    AVAILABLE = "available"
    HELD = "held"
    BOOKED = "booked"
    UNAVAILABLE = "unavailable"


class HeldKind(StrEnum):
    """FR-09: a Held slot states its claim type."""

    RECRUITMENT_HOLD = "recruitment_hold"
    SOFT_LOCK = "soft_lock"


class UnavailableReason(StrEnum):
    PAST = "past"
    SUSPENDED = "suspended"


@dataclass(frozen=True)
class CourtOccupancy:
    """The public part of an occupancy claim: what, when and until when. No owner."""

    court_id: int
    kind: ClaimKind
    status: ClaimStatus
    start: datetime
    end: datetime
    expires_at: datetime | None

    def blocks(self, now: datetime) -> bool:
        """An active booking always blocks; a hold or soft lock only before its expiry."""
        if self.status is not ClaimStatus.ACTIVE:
            return False
        if self.kind is ClaimKind.BOOKING:
            return True
        return self.expires_at is not None and now < self.expires_at

    def overlaps(self, start: datetime, end: datetime) -> bool:
        return self.start < end and start < self.end


@dataclass(frozen=True)
class SlotView:
    start: datetime
    end: datetime
    price: int
    status: SlotStatus
    held_kind: HeldKind | None = None
    unavailable_reason: UnavailableReason | None = None


@dataclass(frozen=True)
class CourtSchedule:
    court: Court
    day: date
    slots: tuple[SlotView, ...]

    @property
    def available_count(self) -> int:
        return sum(1 for slot in self.slots if slot.status is SlotStatus.AVAILABLE)


_HELD_KIND = {
    ClaimKind.TEMPORARY_HOLD: HeldKind.RECRUITMENT_HOLD,
    ClaimKind.SOFT_LOCK: HeldKind.SOFT_LOCK,
}


def label_slot(
    start: datetime,
    end: datetime,
    court_status: CourtStatus,
    occupancies: list[CourtOccupancy],
    now: datetime,
) -> tuple[SlotStatus, HeldKind | None, UnavailableReason | None]:
    """The single FR-09 label of one slot."""
    blocking = [o for o in occupancies if o.overlaps(start, end) and o.blocks(now)]
    if any(o.kind is ClaimKind.BOOKING for o in blocking):
        return SlotStatus.BOOKED, None, None
    if blocking:  # at most one valid claim per interval (ex_court_claims_no_overlap)
        return SlotStatus.HELD, _HELD_KIND[blocking[0].kind], None
    if start <= now:
        return SlotStatus.UNAVAILABLE, None, UnavailableReason.PAST
    if court_status is not CourtStatus.ACTIVE:
        return SlotStatus.UNAVAILABLE, None, UnavailableReason.SUSPENDED
    return SlotStatus.AVAILABLE, None, None


def build_court_schedule(
    court: Court,
    day: date,
    venue: VenueConfig,
    occupancies: list[CourtOccupancy],
    now: datetime,
    slot_length: timedelta,
) -> CourtSchedule:
    """Label and price every slot of one court on one local day."""
    prices = PricePolicy(slot_length)
    own = [o for o in occupancies if o.court_id == court.id]
    slots = []
    for start, end in day_slots(day, venue, slot_length):
        status, held_kind, reason = label_slot(start, end, court.status, own, now)
        slots.append(
            SlotView(
                start=start,
                end=end,
                price=prices.slot_price(start, venue),
                status=status,
                held_kind=held_kind,
                unavailable_reason=reason,
            )
        )
    return CourtSchedule(court=court, day=day, slots=tuple(slots))
