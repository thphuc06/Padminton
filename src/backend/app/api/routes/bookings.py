"""F03 HTTP endpoints for UC-05 and the player's own booking history."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.api.deps import CurrentActor, DbConnection, get_access_policy
from app.core.clock import Clock, get_clock
from app.domain.access_policy import AccessPolicy
from app.domain.booking import MAX_HEADCOUNT, Booking, BookingQuote
from app.domain.enums import ClaimStatus
from app.domain.errors import FieldError, InvalidInput
from app.domain.interval import CourtInterval, IntervalPolicy
from app.domain.policy_parameters import PolicyParameters, get_policy_parameters
from app.domain.timezone import BUSINESS_TZ
from app.repositories.bookings import SqlBookingRepository
from app.repositories.claims import SqlClaimRepository
from app.repositories.unit_of_work import UnitOfWork
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository
from app.services.booking_service import BookingService
from app.services.interval_validation import IntervalValidator

router = APIRouter(tags=["bookings"])
ClockDep = Annotated[Clock, Depends(get_clock)]
LockId = Annotated[int, Path(gt=0, le=2**63 - 1)]


def get_booking_service(
    connection: DbConnection,
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: ClockDep,
    params: Annotated[PolicyParameters, Depends(get_policy_parameters)],
) -> BookingService:
    claims = SqlClaimRepository(connection)
    return BookingService(
        SqlBookingRepository(connection),
        claims,
        SqlCourtRepository(connection),
        SqlVenueRepository(connection),
        IntervalValidator(IntervalPolicy(params.slot_length), claims),
        UnitOfWork(connection),
        access,
        clock,
        params,
    )


BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]


class StartBookingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    court_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    start: AwareDatetime
    end: AwareDatetime

    def to_interval(self) -> CourtInterval:
        try:
            return CourtInterval(
                self.court_id, self.start.astimezone(BUSINESS_TZ), self.end.astimezone(BUSINESS_TZ)
            )
        except (OverflowError, ValueError):
            raise InvalidInput(
                [FieldError("interval", "invalid_interval", "Enter a valid interval.")]
            ) from None


class ConfirmBookingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    headcount: Annotated[int, Field(strict=True, ge=1, le=MAX_HEADCOUNT)]
    accepted_total: Annotated[int, Field(strict=True, gt=0)]


class BookingQuoteOut(BaseModel):
    lock_id: int
    court_name: str
    start: datetime
    end: datetime
    slot_prices: tuple[int, ...]
    peak_slots: tuple[bool, ...]
    total: int
    expires_at: datetime
    cancellation_deadline: datetime
    server_time: datetime

    @classmethod
    def of(cls, quote: BookingQuote) -> "BookingQuoteOut":
        return cls(
            lock_id=quote.lock_id,
            court_name=quote.court_name,
            start=quote.price.start.astimezone(BUSINESS_TZ),
            end=quote.price.end.astimezone(BUSINESS_TZ),
            slot_prices=quote.price.slot_prices,
            peak_slots=quote.price.peak_slots,
            total=quote.price.total,
            expires_at=quote.expires_at.astimezone(BUSINESS_TZ),
            cancellation_deadline=quote.cancellation_deadline.astimezone(BUSINESS_TZ),
            server_time=quote.server_time.astimezone(BUSINESS_TZ),
        )


class BookingOut(BaseModel):
    id: int
    court_id: int
    court_name: str
    start: datetime
    end: datetime
    headcount: int
    total_price: int
    status: Literal["confirmed", "canceled"]
    from_recruitment: bool

    @classmethod
    def of(cls, booking: Booking) -> "BookingOut":
        return cls(
            id=booking.id,
            court_id=booking.court_id,
            court_name=booking.court_name,
            start=booking.start.astimezone(BUSINESS_TZ),
            end=booking.end.astimezone(BUSINESS_TZ),
            headcount=booking.headcount,
            total_price=booking.total_price,
            status="canceled" if booking.status is ClaimStatus.CANCELED else "confirmed",
            from_recruitment=booking.from_recruitment,
        )


class MyBookingsOut(BaseModel):
    bookings: list[BookingOut]
    server_time: datetime


@router.put("/booking-attempts/{operation_id}")
def start_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    operation_id: UUID,
    body: StartBookingIn,
) -> BookingQuoteOut:
    """Acquire a soft lock or resume the same operation without extending it."""
    return BookingQuoteOut.of(service.start_direct(actor, operation_id, body.to_interval()))


@router.post("/booking-attempts/{lock_id}/confirm", status_code=201)
def confirm_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    lock_id: LockId,
    body: ConfirmBookingIn,
) -> BookingOut:
    """Recheck the exact lock and accepted total, then atomically confirm the booking."""
    return BookingOut.of(
        service.confirm_direct(
            actor, body.operation_id, lock_id, body.headcount, body.accepted_total
        )
    )


@router.delete("/booking-attempts/{operation_id}/{lock_id}", status_code=204)
def release_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    operation_id: UUID,
    lock_id: LockId,
) -> None:
    """Release an unconfirmed lock owned by this player and operation."""
    service.release_attempt(actor, operation_id, lock_id)


@router.get("/bookings/me")
def my_bookings(actor: CurrentActor, service: BookingServiceDep, clock: ClockDep) -> MyBookingsOut:
    return MyBookingsOut(
        bookings=[BookingOut.of(item) for item in service.list_mine(actor)],
        server_time=clock.now().astimezone(BUSINESS_TZ),
    )
