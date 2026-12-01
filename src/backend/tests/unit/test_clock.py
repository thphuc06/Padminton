from datetime import UTC, datetime, timedelta

import pytest

from app.core.clock import BUSINESS_TZ, FrozenClock, SystemClock, TestClock, require_aware


def test_frozen_clock_returns_the_same_instant_until_moved(frozen_clock: FrozenClock) -> None:
    first = frozen_clock.now()
    assert frozen_clock.now() == first

    frozen_clock.advance(timedelta(minutes=15))
    assert frozen_clock.now() == first + timedelta(minutes=15)


def test_frozen_clock_compares_across_time_zones(frozen_clock: FrozenClock) -> None:
    # 10:00 in Ho Chi Minh City is 03:00 UTC (PA4 TR3: runners stay on UTC).
    assert frozen_clock.now() == datetime(2026, 12, 8, 3, 0, tzinfo=UTC)


def test_naive_datetimes_are_rejected() -> None:
    naive = datetime(2026, 12, 8, 10, 0)  # noqa: DTZ001 - deliberately naive
    with pytest.raises(ValueError, match="timezone-aware"):
        FrozenClock(naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        require_aware(naive)


def test_system_clock_is_timezone_aware() -> None:
    assert SystemClock().now().tzinfo is not None


def test_test_clock_can_be_set_and_reset() -> None:
    clock = TestClock()
    assert not clock.is_set

    at = datetime(2026, 12, 8, 12, 0, 1, tzinfo=BUSINESS_TZ)
    clock.set(at)
    assert clock.is_set
    assert clock.now() == at

    clock.reset()
    assert not clock.is_set
    assert clock.now() != at
