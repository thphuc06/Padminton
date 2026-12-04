"""F02 Court information and availability: UC-04 (FR-07-FR-09). Public: no log-in needed.

Responses never contain an owner, a customer name or contact data (BR-16, NFR-15): the
schedule only says whether a slot is booked, held (and by which kind of claim) or free.
"""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel

from app.api.deps import get_schedule_service
from app.domain.enums import CourtStatus
from app.domain.schedule import CourtSchedule, HeldKind, SlotStatus, UnavailableReason
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court, VenueConfig
from app.services.schedule_service import ScheduleService

router = APIRouter(tags=["courts"])

ScheduleServiceDep = Annotated[ScheduleService, Depends(get_schedule_service)]


def _hh_mm(minute_of_day: int) -> str:
    return f"{minute_of_day // 60:02d}:{minute_of_day % 60:02d}"


class PriceRuleOut(BaseModel):
    start: str  # "17:00", local time of day
    end: str  # "21:00", exclusive
    price: int  # VND per slot


class VenueOut(BaseModel):
    """FR-07: address, operating hours and the price list of the facility."""

    name: str
    address: str
    opening_time: str  # "05:00"
    closing_time: str  # "22:00"
    time_zone: str
    slot_minutes: int
    base_price: int  # VND per slot outside the peak periods
    price_rules: list[PriceRuleOut]

    @classmethod
    def of(cls, venue: VenueConfig, slot_minutes: int) -> "VenueOut":
        return cls(
            name=venue.name,
            address=venue.address,
            opening_time=_hh_mm(venue.opening_minute),
            closing_time=_hh_mm(venue.closing_minute),
            time_zone=str(BUSINESS_TZ),
            slot_minutes=slot_minutes,
            base_price=venue.base_price,
            price_rules=[
                PriceRuleOut(start=_hh_mm(r.start_minute), end=_hh_mm(r.end_minute), price=r.price)
                for r in venue.price_rules
            ],
        )


class CourtOut(BaseModel):
    id: int
    name: str
    description: str | None
    status: CourtStatus

    @classmethod
    def of(cls, court: Court) -> "CourtOut":
        return cls(id=court.id, name=court.name, description=court.description, status=court.status)


class SlotOut(BaseModel):
    start: datetime  # ISO 8601 with +07:00
    end: datetime
    price: int
    status: SlotStatus
    held_kind: HeldKind | None
    unavailable_reason: UnavailableReason | None


class CourtScheduleOut(BaseModel):
    court: CourtOut
    available_slots: int
    slots: list[SlotOut]

    @classmethod
    def of(cls, schedule: CourtSchedule) -> "CourtScheduleOut":
        return cls(
            court=CourtOut.of(schedule.court),
            available_slots=schedule.available_count,
            slots=[
                SlotOut(
                    start=s.start.astimezone(BUSINESS_TZ),
                    end=s.end.astimezone(BUSINESS_TZ),
                    price=s.price,
                    status=s.status,
                    held_kind=s.held_kind,
                    unavailable_reason=s.unavailable_reason,
                )
                for s in schedule.slots
            ],
        )


class ScheduleOut(BaseModel):
    date: date
    courts: list[CourtScheduleOut]


@router.get("/venue")
def read_venue(schedule: ScheduleServiceDep) -> VenueOut:
    """FR-07: the facility's address, operating hours and price list."""
    slot_minutes = int(schedule.slot_length.total_seconds() // 60)
    return VenueOut.of(schedule.get_venue(), slot_minutes)


@router.get("/courts")
def list_courts(schedule: ScheduleServiceDep) -> list[CourtOut]:
    """FR-07: every court with its description and Active/Suspended status."""
    return [CourtOut.of(court) for court in schedule.list_courts()]


@router.get("/courts/{court_id}")
def read_court(court_id: Annotated[int, Path(ge=1)], schedule: ScheduleServiceDep) -> CourtOut:
    return CourtOut.of(schedule.get_court(court_id))


@router.get("/schedule")
def read_schedule(
    schedule: ScheduleServiceDep,
    day: Annotated[date | None, Query(alias="date", description="YYYY-MM-DD, venue time")] = None,
    court_id: Annotated[int | None, Query(ge=1)] = None,
) -> ScheduleOut:
    """FR-08, FR-09: one label per slot for one court, or for every court, on one day.

    Without `date`, today in Asia/Ho_Chi_Minh according to the server clock.
    """
    result = schedule.get_public_schedule(day, court_id)
    return ScheduleOut(date=result.day, courts=[CourtScheduleOut.of(c) for c in result.courts])
