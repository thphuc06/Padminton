"""Records visible only in the administration schedule (UC-12)."""

from dataclasses import dataclass

from app.domain.booking import BookingSource
from app.domain.schedule import CourtOccupancy


@dataclass(frozen=True)
class FacilityEntry:
    id: int
    occupancy: CourtOccupancy
    owner_name: str
    source: BookingSource | None
    customer_name: str | None
    headcount: int | None
    total_price: int | None
