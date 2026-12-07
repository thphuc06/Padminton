"""Direct booking, hold conversion and cancellation endpoints (UC-05, UC-15, UC-06)."""

from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.api.deps import (
    CurrentActor,
    DbConnection,
    get_access_policy,
    get_claim_service,
    get_unit_of_work,
)
from app.core.clock import Clock, get_clock
from app.domain.access_policy import AccessPolicy
from app.domain.booking import MAX_HEADCOUNT, Booking, BookingQuote, BookingSource, HoldQuote
from app.domain.enums import ClaimStatus
from app.domain.policy_parameters import PolicyParameters, get_policy_parameters
from app.domain.timezone import BUSINESS_TZ
from app.repositories.bookings import SqlBookingRepository
from app.repositories.claims import SqlClaimRepository
from app.repositories.posts import SqlPostRepository
from app.repositories.unit_of_work import UnitOfWork
from app.repositories.venue import SqlCourtRepository, SqlVenueRepository
from app.services.booking_service import BookingService
from app.services.claim_service import ClaimService

router = APIRouter(tags=["bookings"])
ClockDep = Annotated[Clock, Depends(get_clock)]
PolicyDep = Annotated[PolicyParameters, Depends(get_policy_parameters)]
ClaimId = Annotated[int, Path(gt=0, le=2**63 - 1)]


def get_booking_service(
    connection: DbConnection,
    claims: Annotated[ClaimService, Depends(get_claim_service)],
    uow: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: ClockDep,
    params: PolicyDep,
) -> BookingService:
    return BookingService(
        SqlBookingRepository(connection),
        claims,
        SqlClaimRepository(connection),
        SqlCourtRepository(connection),
        SqlVenueRepository(connection),
        SqlPostRepository(connection),
        uow,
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
    confirmed_at: datetime
    canceled_at: datetime | None
    canceled_by: UUID | None
    cancellation_deadline: datetime
    can_cancel: bool

    @classmethod
    def of(cls, booking: Booking, now: datetime, cutoff: timedelta) -> "BookingOut":
        return cls(
            id=booking.id,
            court_id=booking.court_id,
            court_name=booking.court_name,
            start=booking.start.astimezone(BUSINESS_TZ),
            end=booking.end.astimezone(BUSINESS_TZ),
            headcount=booking.headcount,
            total_price=booking.total_price,
            status="canceled" if booking.status is ClaimStatus.CANCELED else "confirmed",
            from_recruitment=booking.post_id is not None,
            confirmed_at=booking.confirmed_at.astimezone(BUSINESS_TZ),
            canceled_at=booking.canceled_at.astimezone(BUSINESS_TZ)
            if booking.canceled_at
            else None,
            canceled_by=booking.canceled_by,
            cancellation_deadline=(booking.start - cutoff).astimezone(BUSINESS_TZ),
            can_cancel=booking.can_cancel(now, cutoff),
        )


class ExternalBookingOut(BookingOut):
    source: BookingSource
    customer_name: str | None
    customer_contact: str | None
    entered_by_name: str
    canceled_by_name: str | None

    @classmethod
    def from_external(
        cls, booking: Booking, now: datetime, cutoff: timedelta
    ) -> "ExternalBookingOut":
        return cls(
            **BookingOut.of(booking, now, cutoff).model_dump(),
            source=booking.source,
            customer_name=booking.customer_name,
            customer_contact=booking.customer_contact,
            entered_by_name=booking.entered_by_name,
            canceled_by_name=booking.canceled_by_name,
        )


class ExternalBookingsOut(BaseModel):
    date: date
    server_time: datetime
    bookings: list[ExternalBookingOut]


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
    return BookingQuoteOut.of(
        service.start_direct(actor, operation_id, body.court_id, body.start, body.end)
    )


@router.post("/booking-attempts/{lock_id}/confirm", status_code=201)
def confirm_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    lock_id: ClaimId,
    body: ConfirmBookingIn,
    clock: ClockDep,
    policy: PolicyDep,
) -> BookingOut:
    """Recheck the exact lock and accepted total, then atomically confirm the booking."""
    return BookingOut.of(
        service.confirm_direct(
            actor, body.operation_id, lock_id, body.headcount, body.accepted_total
        ),
        clock.now(),
        policy.cancellation_cutoff,
    )


@router.delete("/booking-attempts/{operation_id}/{lock_id}", status_code=204)
def release_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    operation_id: UUID,
    lock_id: ClaimId,
) -> None:
    """Release an unconfirmed lock owned by this player and operation."""
    service.release_attempt(actor, operation_id, lock_id)


@router.get("/bookings/me")
def my_bookings(
    actor: CurrentActor, service: BookingServiceDep, clock: ClockDep, policy: PolicyDep
) -> MyBookingsOut:
    bookings = service.list_mine(actor)
    now = clock.now().astimezone(BUSINESS_TZ)
    return MyBookingsOut(
        bookings=[BookingOut.of(item, now, policy.cancellation_cutoff) for item in bookings],
        server_time=now,
    )


@router.get("/bookings/external")
def external_bookings(
    actor: CurrentActor,
    service: BookingServiceDep,
    clock: ClockDep,
    policy: PolicyDep,
    day: Annotated[date | None, Query(alias="date")] = None,
) -> ExternalBookingsOut:
    """Admin-only external bookings and their audit details for A-05."""
    now = clock.now().astimezone(BUSINESS_TZ)
    day = day or now.date()
    items = service.list_external(
        actor,
        datetime.combine(day, time.min, tzinfo=BUSINESS_TZ),
        datetime.combine(day, time.max, tzinfo=BUSINESS_TZ),
    )
    return ExternalBookingsOut(
        date=day,
        server_time=now,
        bookings=[
            ExternalBookingOut.from_external(item, now, policy.cancellation_cutoff)
            for item in items
        ],
    )


@router.get("/bookings/{booking_id}")
def cancellation_details(
    actor: CurrentActor,
    service: BookingServiceDep,
    booking_id: ClaimId,
    clock: ClockDep,
    policy: PolicyDep,
) -> BookingOut:
    """UC-06: authorized booking details and current cancellation eligibility."""
    return BookingOut.of(
        service.cancellation_details(actor, booking_id), clock.now(), policy.cancellation_cutoff
    )


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(
    actor: CurrentActor,
    service: BookingServiceDep,
    booking_id: ClaimId,
    clock: ClockDep,
    policy: PolicyDep,
) -> BookingOut:
    """UC-06: release occupancy once and return the stored cancellation result on retry."""
    return BookingOut.of(
        service.cancel_booking(actor, booking_id), clock.now(), policy.cancellation_cutoff
    )


# --- F09: confirm a recruitment post's hold as its court booking (UC-15) -------------------

PostId = Annotated[int, Path(gt=0, le=2**63 - 1)]


class HoldQuoteOut(BaseModel):
    post_id: int
    court_id: int
    court_name: str
    start: datetime
    end: datetime
    slot_prices: tuple[int, ...]
    peak_slots: tuple[bool, ...]
    total: int
    min_headcount: int  # h + q, also the prefilled headcount (FR-47, BR-18)
    hold_expires_at: datetime
    cancellation_deadline: datetime
    server_time: datetime

    @classmethod
    def of(cls, quote: HoldQuote) -> "HoldQuoteOut":
        return cls(
            post_id=quote.post_id,
            court_id=quote.court_id,
            court_name=quote.court_name,
            start=quote.price.start.astimezone(BUSINESS_TZ),
            end=quote.price.end.astimezone(BUSINESS_TZ),
            slot_prices=quote.price.slot_prices,
            peak_slots=quote.price.peak_slots,
            total=quote.price.total,
            min_headcount=quote.min_headcount,
            hold_expires_at=quote.expires_at.astimezone(BUSINESS_TZ),
            cancellation_deadline=quote.cancellation_deadline.astimezone(BUSINESS_TZ),
            server_time=quote.server_time.astimezone(BUSINESS_TZ),
        )


class ConvertHoldIn(BaseModel):
    """The exact hold the host confirms, the headcount p and the accepted total (UC-15)."""

    model_config = ConfigDict(extra="forbid")

    court_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
    start: AwareDatetime
    end: AwareDatetime
    # Checked by the service against h + q and the smallint limit (BR-18).
    headcount: Annotated[int, Field(strict=True)]
    accepted_total: Annotated[int, Field(strict=True, gt=0)]


@router.get("/posts/{post_id}/booking-quote")
def hold_quote(actor: CurrentActor, service: BookingServiceDep, post_id: PostId) -> HoldQuoteOut:
    """UC-15 step 1 (host only): the current quote of the hold and p prefilled as h + q."""
    return HoldQuoteOut.of(service.hold_quote(actor, post_id))


@router.post("/posts/{post_id}/booking", status_code=201)
def convert_hold(
    actor: CurrentActor,
    service: BookingServiceDep,
    post_id: PostId,
    body: ConvertHoldIn,
    response: Response,
    clock: ClockDep,
    policy: PolicyDep,
) -> BookingOut:
    """UC-15 (host only): replace the post's hold with one linked booking (FR-47-FR-49).

    201 with the new booking; 200 with the same booking when the hold was already converted
    (AC-46). Nothing is written on any rejection.
    """
    booking, created = service.convert_hold(
        actor,
        post_id,
        body.court_id,
        body.start,
        body.end,
        body.headcount,
        body.accepted_total,
    )
    if not created:
        response.status_code = 200
    return BookingOut.of(booking, clock.now(), policy.cancellation_cutoff)
