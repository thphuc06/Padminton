"""Test-only endpoint that sets the server clock (PA4 Section 2.5, risk TR2).

This router is registered ONLY when APP_ENV=test. Production never includes it, and CI
checks that /test/clock returns 404 and is absent from /openapi.json with APP_ENV=production.

Contract used by the system and Playwright tests:
- GET    /test/clock  -> {"now": "<ISO 8601 with offset>", "frozen": bool}
- PUT    /test/clock  body {"now": "2026-12-08T10:15:00+07:00"} -> same shape; the time stays
                      frozen at that instant until it is set again or reset
- DELETE /test/clock  -> back to the real server time
"""

from datetime import datetime

from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel

from app.core.clock import BUSINESS_TZ, TestClock

router = APIRouter(prefix="/test/clock", tags=["test"])


class ClockState(BaseModel):
    now: datetime
    frozen: bool


class SetClock(BaseModel):
    now: AwareDatetime


def _state(clock: TestClock) -> ClockState:
    return ClockState(now=clock.now().astimezone(BUSINESS_TZ), frozen=clock.is_set)


@router.get("")
def read_clock(request: Request) -> ClockState:
    return _state(request.app.state.clock)


@router.put("")
def set_clock(body: SetClock, request: Request) -> ClockState:
    clock: TestClock = request.app.state.clock
    clock.set(body.now)
    return _state(clock)


@router.delete("")
def reset_clock(request: Request) -> ClockState:
    clock: TestClock = request.app.state.clock
    clock.reset()
    return _state(clock)
