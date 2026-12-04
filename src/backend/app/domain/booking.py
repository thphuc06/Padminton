"""Values used by the booking service (PA3 Sections 4 and 5)."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.interval import CourtInterval
from app.domain.pricing import Quote

# PA3 stores bookings.headcount as PostgreSQL smallint.
MAX_HEADCOUNT = 32767


class LockOperation(StrEnum):
    DIRECT = "direct_booking"
    EXTERNAL = "external_booking"


@dataclass(frozen=True)
class SoftLock:
    id: int
    operation_id: UUID
    operation: LockOperation
    owner_id: UUID
    interval: CourtInterval
    kind: ClaimKind
    status: ClaimStatus
    expires_at: datetime | None


@dataclass(frozen=True)
class BookingQuote:
    lock_id: int
    court_name: str
    price: Quote
    expires_at: datetime
    cancellation_deadline: datetime
    server_time: datetime


@dataclass(frozen=True)
class Booking:
    id: int
    court_id: int
    court_name: str
    start: datetime
    end: datetime
    headcount: int
    total_price: int
    status: ClaimStatus
    from_recruitment: bool
