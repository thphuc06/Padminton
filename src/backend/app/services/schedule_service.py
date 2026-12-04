"""ScheduleService, public part (PA3 Section 4.2.4; UC-04; FR-07-FR-09).

Guests and players see the courts, the venue's address, operating hours and price list, and
each court's daily schedule without logging in. getAdminSchedule, getBookingDetails and
listOwnBookings of PA3 belong to F05 and F03 and are added by those features.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.core.clock import Clock
from app.domain.errors import NotFound
from app.domain.interval import operating_window
from app.domain.policy_parameters import PolicyParameters
from app.domain.schedule import CourtSchedule, build_court_schedule
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court, VenueConfig
from app.services.ports import ClaimRepository, CourtRepository, VenueRepository


@dataclass(frozen=True)
class DaySchedule:
    day: date
    venue: VenueConfig
    courts: tuple[CourtSchedule, ...]


class ScheduleService:
    def __init__(
        self,
        venues: VenueRepository,
        courts: CourtRepository,
        claims: ClaimRepository,
        clock: Clock,
        parameters: PolicyParameters,
    ) -> None:
        self._venues = venues
        self._courts = courts
        self._claims = claims
        self._clock = clock
        self._parameters = parameters

    @property
    def slot_length(self) -> timedelta:
        """Δ of PA2 Table 5.3a (60 minutes)."""
        return self._parameters.slot_length

    def get_venue(self) -> VenueConfig:
        venue = self._venues.get_venue()
        if venue is None:
            raise NotFound("The venue is not configured.")
        return venue

    def list_courts(self) -> list[Court]:
        return self._courts.list_courts()

    def get_court(self, court_id: int) -> Court:
        court = self._courts.get_court(court_id)
        if court is None:
            raise NotFound("Court not found.")
        return court

    def get_public_schedule(
        self, day: date | None = None, court_id: int | None = None
    ) -> DaySchedule:
        """Every slot of one court (or of every court) on one local day, labelled (FR-09).

        The server time is sampled once, so every slot of the response is judged at the same
        instant. Without a date, the venue's current local date is used.
        """
        now = self._clock.now()
        target_day = day or now.astimezone(BUSINESS_TZ).date()
        venue = self.get_venue()
        courts = [self.get_court(court_id)] if court_id is not None else self.list_courts()

        opening, closing = operating_window(target_day, venue)
        occupancies = (
            self._claims.list_occupancies([c.id for c in courts], opening, closing)
            if courts
            else []
        )
        schedules = tuple(
            build_court_schedule(
                court, target_day, venue, occupancies, now, self._parameters.slot_length
            )
            for court in courts
        )
        return DaySchedule(day=target_day, venue=venue, courts=schedules)
