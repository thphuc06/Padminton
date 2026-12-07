"""What a search of the recruitment board asks for (F07: UC-09; FR-36-FR-38; BR-13, BR-19).

Rules without HTTP or SQL: the accepted filter values and what they mean. The repository turns
a BoardQuery into SQL, because filtering and sorting run in the database (PA3 DG-04).

Filters are combined with AND (FR-37):

- skill: the post's accepted range contains the selected level;
- date: the session starts on that day in the venue time zone;
- start_from / start_to: the session starts at this time of day or later / at this time or
  earlier. Both ends are included.

Sorting by skill uses the lowest accepted level; equal levels are ordered by ascending start
time in both directions (UC-09 step 4, BR-13).
"""

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

from app.domain.enums import SkillLevel
from app.domain.errors import FieldError, InvalidInput
from app.domain.timezone import BUSINESS_TZ

_TIME_OF_DAY = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")


class BoardSort(StrEnum):
    START = "start"  # playing start time
    SKILL = "skill"  # lowest accepted level


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


@dataclass(frozen=True)
class BoardFilter:
    """The filters as the user chose them; None means the filter is not used."""

    skill: int | None = None
    day: date | None = None
    start_from: str | None = None  # "HH:MM", venue time
    start_to: str | None = None  # "HH:MM", venue time


@dataclass(frozen=True)
class BoardQuery:
    """A checked search, ready for the repository."""

    now: datetime  # server time: only posts still accepting requests are searched (BR-19)
    skill: SkillLevel | None
    day_start: datetime | None  # the session starts at or after this instant ...
    day_end: datetime | None  # ... and before this one
    start_from: time | None
    start_to: time | None
    sort: BoardSort
    order: SortOrder


def _time_of_day(value: str | None, field: str, errors: list[FieldError]) -> time | None:
    if value is None:
        return None
    match = _TIME_OF_DAY.fullmatch(value)
    if match is None:
        errors.append(FieldError(field, "invalid_time", "Use a time of day such as 18:00."))
        return None
    return time(int(match[1]), int(match[2]))


def _day_bounds(day: date | None) -> tuple[datetime | None, datetime | None]:
    """[00:00 of the day, 00:00 of the next day) in the venue time zone."""
    if day is None:
        return None, None
    start = datetime.combine(day, time.min, tzinfo=BUSINESS_TZ)
    # The last representable day has no next day, and nothing starts after it.
    end = start + timedelta(days=1) if day < date.max else None
    return start, end


def build_board_query(
    filters: BoardFilter, sort: BoardSort, order: SortOrder, now: datetime
) -> BoardQuery:
    """Check the filter values and report every invalid one at once (422)."""
    errors: list[FieldError] = []

    skill: SkillLevel | None = None
    if filters.skill is not None:
        if filters.skill in SkillLevel:
            skill = SkillLevel(filters.skill)
        else:
            errors.append(
                FieldError(
                    "skill", "out_of_range", "Select a skill level from 1 (Weak) to 5 (Good)."
                )
            )

    start_from = _time_of_day(filters.start_from, "start_from", errors)
    start_to = _time_of_day(filters.start_to, "start_to", errors)
    if start_from is not None and start_to is not None and start_from > start_to:
        errors.append(
            FieldError(
                "start_to", "before_start_from", "The latest start cannot be before the earliest."
            )
        )

    if errors:
        raise InvalidInput(errors)
    day_start, day_end = _day_bounds(filters.day)
    return BoardQuery(
        now=now,
        skill=skill,
        day_start=day_start,
        day_end=day_end,
        start_from=start_from,
        start_to=start_to,
        sort=sort,
        order=order,
    )
