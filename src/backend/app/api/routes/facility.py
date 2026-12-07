"""Administrator configuration, schedule and external bookings (F05)."""

from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.api.deps import AdminActor, DbConnection, get_unit_of_work
from app.api.routes.bookings import (
    BookingQuoteOut,
    BookingServiceDep,
    ClaimId,
    ClockDep,
    ConfirmBookingIn,
    ExternalBookingOut,
    PolicyDep,
    StartBookingIn,
)
from app.api.routes.courts import CourtOut, CourtScheduleOut, ScheduleOut, VenueOut
from app.domain.booking import BookingSource, ExternalCustomer
from app.domain.enums import ClaimKind, ClaimStatus, CourtStatus
from app.domain.facility import FacilityEntry
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import PriceRule
from app.repositories.facility import SqlFacilityRepository
from app.services.facility_service import MAX_PRICE, FacilityService
from app.services.ports import UnitOfWork

router = APIRouter(prefix="/admin", tags=["administration"])


def get_facility_service(
    connection: DbConnection,
    clock: ClockDep,
    policy: PolicyDep,
    transaction: Annotated[UnitOfWork, Depends(get_unit_of_work)],
) -> FacilityService:
    return FacilityService(
        SqlFacilityRepository(connection), transaction, clock, policy.slot_length
    )


FacilityDep = Annotated[FacilityService, Depends(get_facility_service)]
Price = Annotated[int, Field(strict=True, gt=0, le=MAX_PRICE)]
Hour = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):00$")]
RuleEnd = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-4]):00$")]


class CourtSettingsOut(BaseModel):
    venue: VenueOut
    courts: list[CourtOut]
    upcoming: dict[int, int]


class CourtIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Annotated[str, Field(min_length=1, max_length=50)]
    description: Annotated[str, Field(max_length=500)] | None = None
    status: CourtStatus = CourtStatus.ACTIVE


class HoursIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opening_time: time
    closing_time: time


class PriceRuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: Hour
    end: RuleEnd
    price: Price

    def to_rule(self) -> PriceRule:
        return PriceRule(int(self.start[:2]) * 60, int(self.end[:2]) * 60, self.price)


class PricesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_price: Price
    price_rules: Annotated[list[PriceRuleIn], Field(max_length=24)]


class FacilityEntryOut(BaseModel):
    id: int
    court_id: int
    kind: ClaimKind
    status: ClaimStatus
    start: datetime
    end: datetime
    expires_at: datetime | None
    owner_name: str
    source: BookingSource | None
    customer_name: str | None
    headcount: int | None
    total_price: int | None

    @classmethod
    def of(cls, entry: FacilityEntry) -> "FacilityEntryOut":
        claim = entry.occupancy
        return cls(
            id=entry.id,
            court_id=claim.court_id,
            kind=claim.kind,
            status=claim.status,
            start=claim.start.astimezone(BUSINESS_TZ),
            end=claim.end.astimezone(BUSINESS_TZ),
            expires_at=claim.expires_at.astimezone(BUSINESS_TZ) if claim.expires_at else None,
            owner_name=entry.owner_name,
            source=entry.source,
            customer_name=entry.customer_name,
            headcount=entry.headcount,
            total_price=entry.total_price,
        )


class FacilityScheduleOut(ScheduleOut):
    entries: list[FacilityEntryOut]


class AdminBookingOut(ExternalBookingOut):
    entered_by: UUID | None
    owner_phone: str | None


class ConfirmExternalIn(ConfirmBookingIn):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source: Literal[BookingSource.TELEPHONE, BookingSource.COUNTER, BookingSource.OTHER]
    customer_name: Annotated[str, Field(min_length=1, max_length=100)]
    customer_contact: Annotated[str, Field(max_length=100)] | None = None


@router.get("/court-settings")
def court_settings(_actor: AdminActor, service: FacilityDep) -> CourtSettingsOut:
    venue, courts, upcoming = service.court_settings()
    return CourtSettingsOut(
        venue=VenueOut.of(venue, service.slot_minutes),
        courts=[CourtOut.of(court) for court in courts],
        upcoming=upcoming,
    )


@router.post("/courts", status_code=201)
def create_court(_actor: AdminActor, service: FacilityDep, body: CourtIn) -> CourtOut:
    return CourtOut.of(service.save_court(None, body.name, body.description or None, body.status))


@router.put("/courts/{court_id}")
def update_court(
    _actor: AdminActor,
    service: FacilityDep,
    court_id: ClaimId,
    body: CourtIn,
) -> CourtOut:
    return CourtOut.of(
        service.save_court(court_id, body.name, body.description or None, body.status)
    )


@router.put("/hours")
def save_hours(_actor: AdminActor, service: FacilityDep, body: HoursIn) -> VenueOut:
    venue = service.save_hours(body.opening_time, body.closing_time)
    return VenueOut.of(venue, service.slot_minutes)


@router.put("/prices")
def save_prices(_actor: AdminActor, service: FacilityDep, body: PricesIn) -> VenueOut:
    venue = service.save_prices(body.base_price, [rule.to_rule() for rule in body.price_rules])
    return VenueOut.of(venue, service.slot_minutes)


@router.get("/schedule")
def schedule(
    _actor: AdminActor,
    service: FacilityDep,
    day: Annotated[date | None, Query(alias="date", lt=date.max)] = None,
    court_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
) -> FacilityScheduleOut:
    result, entries = service.schedule(day, court_id)
    return FacilityScheduleOut(
        date=result.day,
        courts=[CourtScheduleOut.of(court) for court in result.courts],
        entries=[FacilityEntryOut.of(entry) for entry in entries],
    )


@router.get("/bookings/{booking_id}")
def booking_details(
    actor: AdminActor,
    service: BookingServiceDep,
    booking_id: ClaimId,
    clock: ClockDep,
    policy: PolicyDep,
) -> AdminBookingOut:
    booking = service.admin_details(actor, booking_id)
    details = ExternalBookingOut.from_external(booking, clock.now(), policy.cancellation_cutoff)
    is_web = details.source is BookingSource.WEB
    return AdminBookingOut(
        **details.model_copy(update={"can_cancel": details.can_cancel and not is_web}).model_dump(),
        entered_by=None if is_web else booking.owner_id,
        owner_phone=booking.owner_phone if is_web else None,
    )


@router.put("/booking-attempts/{operation_id}")
def start_external_booking(
    actor: AdminActor,
    service: BookingServiceDep,
    operation_id: UUID,
    body: StartBookingIn,
) -> BookingQuoteOut:
    return BookingQuoteOut.of(
        service.start_external(actor, operation_id, body.court_id, body.start, body.end)
    )


@router.post("/booking-attempts/{lock_id}/confirm", status_code=201)
def confirm_external_booking(
    actor: AdminActor,
    service: BookingServiceDep,
    lock_id: ClaimId,
    body: ConfirmExternalIn,
    clock: ClockDep,
    policy: PolicyDep,
) -> ExternalBookingOut:
    booking = service.confirm_external(
        actor,
        body.operation_id,
        lock_id,
        body.headcount,
        body.accepted_total,
        ExternalCustomer(body.source, body.customer_name, body.customer_contact or None),
    )
    return ExternalBookingOut.from_external(booking, clock.now(), policy.cancellation_cutoff)


@router.delete("/booking-attempts/{operation_id}/{lock_id}", status_code=204)
def release_external_booking(
    actor: AdminActor,
    service: BookingServiceDep,
    operation_id: UUID,
    lock_id: ClaimId,
) -> None:
    service.release_external(actor, operation_id, lock_id)
