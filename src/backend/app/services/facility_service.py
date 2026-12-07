"""UC-07 facility configuration and UC-12 administration schedule."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Protocol

from app.core.clock import Clock
from app.domain.enums import CourtStatus
from app.domain.errors import FieldError, InvalidInput, NotFound
from app.domain.facility import FacilityEntry
from app.domain.schedule import build_court_schedule
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import Court, PriceRule, VenueConfig
from app.services.ports import CourtRepository, UnitOfWork, VenueRepository
from app.services.schedule_service import DaySchedule

MAX_PRICE = 2**31 - 1  # bookings.total_price is a PostgreSQL integer.


class FacilityRepository(Protocol):
    @property
    def venues(self) -> VenueRepository: ...

    @property
    def courts(self) -> CourtRepository: ...

    def court_name_exists(self, name: str, current_id: int | None) -> bool: ...

    def save_court(
        self,
        court_id: int | None,
        name: str,
        description: str | None,
        status: CourtStatus,
        now: datetime,
    ) -> Court | None: ...

    def upcoming_counts(self, now: datetime) -> dict[int, int]: ...

    def hours_conflicts(
        self,
        opens: time,
        closes: time,
        now: datetime,
        time_zone: str,
    ) -> list[tuple[str, datetime, datetime]]: ...

    def save_hours(self, opens: time, closes: time, now: datetime) -> None: ...

    def save_prices(self, base: int, rules: tuple[PriceRule, ...], now: datetime) -> None: ...

    def schedule_entries(
        self,
        start: datetime,
        end: datetime,
        court_id: int | None,
        now: datetime,
    ) -> list[FacilityEntry]: ...


class FacilityService:
    def __init__(
        self,
        store: FacilityRepository,
        transaction: UnitOfWork,
        clock: Clock,
        slot_length: timedelta,
    ) -> None:
        self._store = store
        self._transaction = transaction
        self._clock = clock
        self._slot_length = slot_length

    @property
    def slot_minutes(self) -> int:
        return int(self._slot_length.total_seconds() // 60)

    def court_settings(self) -> tuple[VenueConfig, list[Court], dict[int, int]]:
        self._transaction.lock_venue("share")
        return (
            self._venue(),
            self._store.courts.list_courts(),
            self._store.upcoming_counts(self._clock.now()),
        )

    def save_court(
        self,
        court_id: int | None,
        name: str,
        description: str | None,
        status: CourtStatus,
    ) -> Court:
        self._transaction.lock_venue("update")
        if self._store.court_name_exists(name, court_id):
            raise InvalidInput(
                [FieldError("name", "court_name_taken", "The court name is in use.")]
            )
        court = self._store.save_court(court_id, name, description, status, self._clock.now())
        if court is None:
            raise NotFound("Court not found.")
        return court

    def save_hours(self, opens: time, closes: time) -> VenueConfig:
        for field, value in (("opening_time", opens), ("closing_time", closes)):
            if value.tzinfo or value.minute or value.second or value.microsecond:
                raise InvalidInput([FieldError(field, "whole_hour", "Choose a whole hour.")])
        if opens >= closes:
            raise InvalidInput(
                [
                    FieldError(
                        "closing_time", "hours_order", "Closing time must follow opening time."
                    )
                ]
            )
        self._transaction.lock_venue("update")
        venue = replace(self._venue(), opening_time=opens, closing_time=closes)
        now = self._clock.now()
        conflicts = self._store.hours_conflicts(opens, closes, now, str(BUSINESS_TZ))
        if conflicts:
            raise InvalidInput(
                [
                    FieldError(
                        "hours",
                        "occupied_interval",
                        f"{name} · {start.astimezone(BUSINESS_TZ):%d/%m/%Y %H:%M}"
                        f"-{end.astimezone(BUSINESS_TZ):%H:%M}",
                    )
                    for name, start, end in conflicts
                ],
                "The new hours conflict with existing bookings or valid holds.",
            )
        self._check_daily_total(venue)
        self._store.save_hours(opens, closes, now)
        return venue

    def save_prices(self, base: int, rules: list[PriceRule]) -> VenueConfig:
        indexed = sorted(enumerate(rules), key=lambda pair: pair[1].start_minute)
        end = 0
        for index, rule in indexed:
            if not 0 <= rule.start_minute < rule.end_minute <= 1440:
                raise InvalidInput(
                    [FieldError(f"price_rules.{index}.end", "hours_order", "Choose a later end.")]
                )
            if rule.start_minute < end:
                raise InvalidInput(
                    [
                        FieldError(
                            f"price_rules.{index}.start",
                            "overlapping_prices",
                            "Peak price periods must not overlap.",
                        )
                    ]
                )
            end = rule.end_minute
        self._transaction.lock_venue("update")
        price_rules = tuple(rule for _, rule in indexed)
        venue = replace(self._venue(), base_price=base, price_rules=price_rules)
        self._check_daily_total(venue)
        self._store.save_prices(base, price_rules, self._clock.now())
        return venue

    def schedule(
        self,
        day: date | None,
        court_id: int | None,
    ) -> tuple[DaySchedule, list[FacilityEntry]]:
        self._transaction.lock_venue("share")
        venue = self._venue()
        now = self._clock.now().astimezone(BUSINESS_TZ)
        day = day or now.date()
        if court_id is None:
            courts = self._store.courts.list_courts()
        else:
            court = self._store.courts.get_court(court_id)
            if court is None:
                raise NotFound("Court not found.")
            courts = [court]
        start = datetime.combine(day, time.min, BUSINESS_TZ)
        entries = self._store.schedule_entries(start, start + timedelta(days=1), court_id, now)
        occupancies = [entry.occupancy for entry in entries]
        schedule = tuple(
            build_court_schedule(court, day, venue, occupancies, now, self._slot_length)
            for court in courts
        )
        return DaySchedule(day, venue, schedule), entries

    def _venue(self) -> VenueConfig:
        venue = self._store.venues.get_venue()
        if venue is None:
            raise NotFound("The venue is not configured.")
        return venue

    def _check_daily_total(self, venue: VenueConfig) -> None:
        total = sum(
            venue.price_at(minute)
            for minute in range(venue.opening_minute, venue.closing_minute, self.slot_minutes)
        )
        if total > MAX_PRICE:
            raise InvalidInput(
                [FieldError("prices", "daily_total_too_large", "The full-day quote is too large.")]
            )
