"""PricePolicy: slot prices and quotes (BR-05, FR-11, FR-24; PA3 type Quote).

The total of an interval is the sum of its slot prices, in integer VND, and does not depend on
the headcount. Each slot takes the peak price of the rule covering its start (rules are whole
hours and never overlap, FR-24), otherwise the venue's base price.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.interval import CourtInterval
from app.domain.timezone import BUSINESS_TZ
from app.domain.venue import VenueConfig


@dataclass(frozen=True)
class Quote:
    court_id: int
    start: datetime
    end: datetime
    slot_prices: tuple[int, ...]
    total: int
    peak_slots: tuple[bool, ...]


class PricePolicy:
    def __init__(self, slot_length: timedelta) -> None:
        self._slot_length = slot_length

    def slot_price(self, slot_start: datetime, venue: VenueConfig) -> int:
        local = slot_start.astimezone(BUSINESS_TZ)
        return venue.price_at(local.hour * 60 + local.minute)

    def quote(self, interval: CourtInterval, venue: VenueConfig) -> Quote:
        """Price every slot of the interval (it must consist of whole slots, BR-03)."""
        prices: list[int] = []
        peak_slots: list[bool] = []
        start = interval.start
        while start < interval.end:
            prices.append(self.slot_price(start, venue))
            local = start.astimezone(BUSINESS_TZ)
            peak_slots.append(
                any(rule.covers(local.hour * 60 + local.minute) for rule in venue.price_rules)
            )
            start += self._slot_length
        return Quote(
            court_id=interval.court_id,
            start=interval.start,
            end=interval.end,
            slot_prices=tuple(prices),
            total=sum(prices),
            peak_slots=tuple(peak_slots),
        )
