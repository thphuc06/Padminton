"""Server clock (PA3 ADR-004, Clock & Policy Parameters component).

Every time-based rule reads the time only from a Clock, and the API writes business
timestamps from the same clock. Production uses SystemClock. Unit and integration tests
use FrozenClock through FastAPI dependency overrides. The system test environment
(APP_ENV=test) uses TestClock, which a tester sets through the test-only endpoint.
"""

from datetime import UTC, datetime, timedelta
from typing import Protocol

from fastapi import Request

from app.domain.timezone import BUSINESS_TZ as BUSINESS_TZ  # re-exported


def require_aware(value: datetime) -> datetime:
    """Reject naive datetimes: every instant must carry its time zone (PA4 TR3)."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value


class Clock(Protocol):
    def now(self) -> datetime:
        """Return the current server time as a timezone-aware datetime."""
        ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class FrozenClock:
    """A clock that returns a fixed instant until it is moved explicitly."""

    def __init__(self, at: datetime) -> None:
        self._at = require_aware(at)

    def now(self) -> datetime:
        return self._at

    def set(self, at: datetime) -> None:
        self._at = require_aware(at)

    def advance(self, delta: timedelta) -> None:
        self._at = self._at + delta


class TestClock:
    """Settable clock for the system test environment; falls back to the real time."""

    __test__ = False  # not a pytest test class

    def __init__(self) -> None:
        self._frozen: datetime | None = None

    def now(self) -> datetime:
        return self._frozen if self._frozen is not None else datetime.now(UTC)

    @property
    def is_set(self) -> bool:
        return self._frozen is not None

    def set(self, at: datetime) -> None:
        self._frozen = require_aware(at)

    def reset(self) -> None:
        self._frozen = None


def get_clock(request: Request) -> Clock:
    """FastAPI dependency. Override it in tests: app.dependency_overrides[get_clock]."""
    return request.app.state.clock
