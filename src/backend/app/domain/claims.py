"""New occupancy claims (C3 OccupancyClaim; BR-04, BR-07, BR-20; PA3 Section 4.2.5 Court Claims).

A new claim is always a recruitment hold (F06) or a soft lock (F03 direct booking, F05 external
booking). A booking is never inserted on its own: confirmation or conversion turns the existing
claim into a booking (BR-04, BR-15, BR-20), so no availability gap or second claim can appear.

The invariants below mirror the CHECK constraints of court_claims (chk_claim_expiry_by_kind,
chk_claim_expiry_window), so a programming error is caught before SQL. The business reasons a
caller rejects a request (past start, hold window shorter than Hmin, …) are checked by the
caller and reported as InvalidInput, never as these ValueErrors.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums import ClaimKind
from app.domain.interval import CourtInterval, IntervalProblem

INSERTABLE_KINDS = frozenset({ClaimKind.TEMPORARY_HOLD, ClaimKind.SOFT_LOCK})

# The request field each UC-14 problem is reported on, for every endpoint that claims a court
# interval with the fields court_id, start and end.
INTERVAL_PROBLEM_FIELD: dict[IntervalProblem, str] = {
    IntervalProblem.NOT_WHOLE_SLOTS: "start",
    IntervalProblem.OUTSIDE_OPERATING_HOURS: "start",
    IntervalProblem.IN_PAST: "start",
    IntervalProblem.COURT_SUSPENDED: "court_id",
}


def _is_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


@dataclass(frozen=True)
class NewClaim:
    """An occupancy right about to be written: who claims which interval, and until when."""

    court_id: int
    owner_id: UUID
    interval: CourtInterval
    kind: ClaimKind
    created_at: datetime
    expires_at: datetime

    def __post_init__(self) -> None:
        if self.kind not in INSERTABLE_KINDS:
            raise ValueError("only a hold or a soft lock is inserted; a booking replaces one")
        if self.interval.court_id != self.court_id:
            raise ValueError("the interval belongs to another court")
        if not (_is_aware(self.created_at) and _is_aware(self.expires_at)):
            raise ValueError("claim instants must be timezone-aware")
        # A hold or soft lock expires after it is created and never after play starts
        # (BR-07: start - C; BR-20: min(created + S, start)).
        if not self.created_at < self.expires_at <= self.interval.start:
            raise ValueError("expected created_at < expires_at <= interval start")
