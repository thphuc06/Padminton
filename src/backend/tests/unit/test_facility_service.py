"""UC-07 validation independent of PostgreSQL."""

from datetime import time
from unittest.mock import Mock

import pytest

from app.domain.errors import InvalidInput
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.venue import PriceRule, VenueConfig
from app.services.facility_service import MAX_PRICE, FacilityRepository, FacilityService
from app.services.ports import UnitOfWork
from tests.unit.fakes import FakeVenues


@pytest.fixture
def config(frozen_clock):
    venue = VenueConfig("Padminton", "VN", time(5), time(22), MAX_PRICE // 17)
    store = Mock(spec=FacilityRepository)
    store.venues = FakeVenues(venue)
    store.hours_conflicts.return_value = []
    transaction = Mock(spec=UnitOfWork)
    service = FacilityService(store, transaction, frozen_clock, DEFAULT_POLICY.slot_length)
    return service, store, frozen_clock


@pytest.mark.parametrize(
    ("opens", "closes", "field", "code"),
    [
        (time(5, 30), time(22), "opening_time", "whole_hour"),
        (time(5), time(5), "closing_time", "hours_order"),
    ],
)
def test_invalid_hours_are_rejected_before_saving(config, opens, closes, field, code):
    service, store, _ = config

    with pytest.raises(InvalidInput) as rejected:
        service.save_hours(opens, closes)

    assert (rejected.value.fields[0].field, rejected.value.fields[0].code) == (field, code)
    store.hours_conflicts.assert_not_called()
    store.save_hours.assert_not_called()


def test_adjacent_peak_hours_each_supply_one_price(config):
    service, store, clock = config
    first = PriceRule(17 * 60, 19 * 60, 150000)
    second = PriceRule(19 * 60, 22 * 60, 165000)

    result = service.save_prices(120000, [second, first])

    assert [result.price_at(hour * 60) for hour in (16, 17, 18, 19, 21)] == [
        120000,
        150000,
        150000,
        165000,
        165000,
    ]
    store.save_prices.assert_called_once_with(120000, (first, second), clock.now())


def test_wider_hours_cannot_make_the_full_day_quote_unstorable(config):
    service, store, _ = config

    with pytest.raises(InvalidInput) as rejected:
        service.save_hours(time(4), time(22))

    assert rejected.value.fields[0].code == "daily_total_too_large"
    store.save_hours.assert_not_called()


def test_higher_price_cannot_make_the_full_day_quote_unstorable(config):
    service, store, _ = config

    with pytest.raises(InvalidInput) as rejected:
        service.save_prices(MAX_PRICE // 17 + 1, [])

    assert rejected.value.fields[0].code == "daily_total_too_large"
    store.save_prices.assert_not_called()
