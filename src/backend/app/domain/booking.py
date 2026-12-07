"""Values used by the booking service (PA3 Sections 4 and 5)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.interval import CourtInterval
from app.domain.pricing import Quote

# PA3 stores bookings.headcount as PostgreSQL smallint.
MAX_HEADCOUNT = 32767


class BookingSource(StrEnum):
    WEB = "web"
    TELEPHONE = "telephone"
    COUNTER = "counter"
    OTHER = "other"


class LockOperation(StrEnum):
    DIRECT = "direct_booking"
    EXTERNAL = "external_booking"


@dataclass(frozen=True)
class ExternalCustomer:
    source: BookingSource
    name: str
    contact: str | None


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
class HoldQuote:
    """F09: what the host accepts before converting a post's hold (UC-15 step 1, FR-47)."""

    post_id: int
    court_id: int
    court_name: str
    price: Quote  # the current quote of the hold's exact interval
    min_headcount: int  # h + q: the booking headcount may not be lower (BR-18)
    expires_at: datetime  # the hold deadline (BR-07)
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
    owner_id: UUID
    source: BookingSource
    confirmed_at: datetime
    canceled_at: datetime | None
    canceled_by: UUID | None
    post_id: int | None
    customer_name: str | None
    customer_contact: str | None
    entered_by_name: str
    canceled_by_name: str | None
    owner_phone: str | None = None

    def can_cancel(self, now: datetime, cutoff: timedelta) -> bool:
        return self.status is ClaimStatus.ACTIVE and now <= self.start - cutoff
