"""Facility configuration and courts (C2 Court; venues, price_rules, courts in PA3 Section 5.2.1).

One venue with several courts (BR-02). Operating hours and prices apply to every court
(FR-23, FR-24); a court only carries its name, description and Active/Suspended status.
"""

from dataclasses import dataclass
from datetime import time

from app.domain.enums import CourtStatus


@dataclass(frozen=True)
class PriceRule:
    """A peak period as minutes of the day, [start_minute, end_minute) (price_rules.minutes)."""

    start_minute: int
    end_minute: int
    price: int

    def covers(self, minute_of_day: int) -> bool:
        return self.start_minute <= minute_of_day < self.end_minute


@dataclass(frozen=True)
class VenueConfig:
    """The single-row venue configuration and its peak-price periods (FR-07, FR-23, FR-24)."""

    name: str
    address: str
    opening_time: time
    closing_time: time
    base_price: int
    price_rules: tuple[PriceRule, ...] = ()

    @property
    def opening_minute(self) -> int:
        return self.opening_time.hour * 60 + self.opening_time.minute

    @property
    def closing_minute(self) -> int:
        return self.closing_time.hour * 60 + self.closing_time.minute

    def price_at(self, minute_of_day: int) -> int:
        """The price of the slot starting at this minute: a peak rule, else the base price."""
        for rule in self.price_rules:
            if rule.covers(minute_of_day):
                return rule.price
        return self.base_price


@dataclass(frozen=True)
class Court:
    """An individually bookable court (courts)."""

    id: int
    name: str
    description: str | None
    status: CourtStatus

    @property
    def accepts_new_claim(self) -> bool:
        """True only for Active courts; interval availability is checked separately (BR-14)."""
        return self.status is CourtStatus.ACTIVE
