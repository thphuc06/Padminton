"""The recruitment board's rules (F07: UC-09; FR-36-FR-38; BR-13, BR-19; AC-35, AC-36).

The filters and the order run in SQL (PA3 DG-04), so their results are checked against
PostgreSQL in tests/integration/test_board_api.py. Here: the accepted filter values, what each
one means, and that the service offers only posts accepting requests at the server's time.
"""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest

from app.core.clock import FrozenClock
from app.domain.actor import Actor
from app.domain.enums import ClaimKind, ClaimStatus, Role, SkillLevel
from app.domain.errors import InvalidInput
from app.domain.recruitment import PostCourtStatus, PostRecord, RecruitmentStatus
from app.domain.recruitment_board import (
    BoardFilter,
    BoardQuery,
    BoardSort,
    SortOrder,
    build_board_query,
)
from app.services.recruitment_query_service import RecruitmentQueryService
from tests.unit.test_recruitment_rules import field_codes, make_post
from tests.unit.test_schedule_rules import at

ONE_SECOND = timedelta(seconds=1)


def build(filters: BoardFilter) -> BoardQuery:
    return build_board_query(filters, BoardSort.START, SortOrder.ASC, at(10))


class FakeBoard:
    """BoardRepository that returns every stored post, so the service's own rule is visible."""

    def __init__(self, *posts: PostRecord) -> None:
        self.posts = list(posts)
        self.queries: list[BoardQuery] = []

    def search(self, query: BoardQuery) -> list[PostRecord]:
        self.queries.append(query)
        return list(self.posts)


def search(board: FakeBoard, now: datetime, actor: Actor | None = None):
    return RecruitmentQueryService(board, FrozenClock(now)).search(actor, BoardFilter())


# --- Filter values (FR-37) ----------------------------------------------------------------------


def test_without_filters_nothing_is_restricted() -> None:
    query = build(BoardFilter())
    assert (query.skill, query.day_start, query.day_end) == (None, None, None)
    assert (query.start_from, query.start_to) == (None, None)
    assert query.now == at(10)


@pytest.mark.parametrize("level", [1, 3, 5])
def test_every_level_of_the_scale_can_be_selected(level: int) -> None:
    assert build(BoardFilter(skill=level)).skill is SkillLevel(level)


@pytest.mark.parametrize("level", [0, 6, -1, 100])
def test_a_level_outside_the_scale_is_rejected(level: int) -> None:
    with pytest.raises(InvalidInput) as error:
        build(BoardFilter(skill=level))
    assert field_codes(error) == {"skill": "out_of_range"}


def test_a_date_means_that_day_in_the_venue_time_zone() -> None:
    query = build(BoardFilter(day=date(2026, 12, 8)))
    # 00:00 in Ho Chi Minh City is 17:00 UTC on the previous day; the end is excluded.
    assert query.day_start == datetime(2026, 12, 7, 17, tzinfo=UTC)
    assert query.day_end == datetime(2026, 12, 8, 17, tzinfo=UTC)


def test_the_last_representable_date_has_no_upper_bound() -> None:
    query = build(BoardFilter(day=date.max))
    assert query.day_start is not None
    assert query.day_end is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [("00:00", time(0)), ("18:00", time(18)), ("18:30", time(18, 30)), ("23:59", time(23, 59))],
)
def test_a_start_time_is_a_time_of_day(value: str, expected: time) -> None:
    query = build(BoardFilter(start_from=value, start_to=value))
    # The same time for both ends is a valid range: sessions starting exactly then.
    assert (query.start_from, query.start_to) == (expected, expected)


@pytest.mark.parametrize(
    "value", ["", "18", "9:00", "24:00", "18:60", "18:00:00", "18:00+07:00", " 18:00", "evening"]
)
def test_another_form_of_start_time_is_rejected(value: str) -> None:
    with pytest.raises(InvalidInput) as error:
        build(BoardFilter(start_from=value, start_to=value))
    assert field_codes(error) == {"start_from": "invalid_time", "start_to": "invalid_time"}


def test_the_latest_start_cannot_be_before_the_earliest() -> None:
    with pytest.raises(InvalidInput) as error:
        build(BoardFilter(start_from="19:00", start_to="18:59"))
    assert field_codes(error) == {"start_to": "before_start_from"}


def test_every_invalid_filter_is_reported_at_once() -> None:
    with pytest.raises(InvalidInput) as error:
        build(BoardFilter(skill=9, start_from="noon", start_to="18:00"))
    assert field_codes(error) == {"skill": "out_of_range", "start_from": "invalid_time"}


def test_all_filters_and_the_order_are_passed_together() -> None:
    # FR-37: the filters are combined; the repository applies every one of them.
    board = FakeBoard()
    filters = BoardFilter(skill=3, day=date(2026, 12, 8), start_from="17:00", start_to="20:00")
    RecruitmentQueryService(board, FrozenClock(at(10))).search(
        None, filters, BoardSort.SKILL, SortOrder.DESC
    )
    (query,) = board.queries
    assert query.skill is SkillLevel.AVERAGE
    assert query.day_start is not None and query.day_end is not None
    assert (query.start_from, query.start_to) == (time(17), time(20))
    assert (query.sort, query.order) == (BoardSort.SKILL, SortOrder.DESC)


def test_an_invalid_filter_searches_nothing() -> None:
    board = FakeBoard(make_post())
    with pytest.raises(InvalidInput):
        RecruitmentQueryService(board, FrozenClock(at(10))).search(None, BoardFilter(skill=0))
    assert board.queries == []


# --- Posts accepting requests (FR-36, BR-19), by server time (NFR-07) ---------------------------


@pytest.mark.parametrize(
    ("now", "listed"),
    [
        (at(13) - ONE_SECOND, True),
        (at(13), False),  # a hold is valid while server time < deadline (BR-07, BR-08)
        (at(13) + ONE_SECOND, False),
    ],
)
def test_a_post_leaves_the_board_when_its_hold_expires(now: datetime, listed: bool) -> None:
    board = FakeBoard(make_post(expires=at(13), start=at(19)))
    assert bool(search(board, now)) is listed


@pytest.mark.parametrize(
    ("now", "listed"),
    [(at(19) - ONE_SECOND, True), (at(19), False), (at(19) + ONE_SECOND, False)],
)
def test_a_secured_post_leaves_the_board_when_play_starts(now: datetime, listed: bool) -> None:
    board = FakeBoard(make_post(kind=ClaimKind.BOOKING, start=at(19)))
    assert bool(search(board, now)) is listed


def test_a_post_with_one_place_left_is_listed_and_a_full_one_is_not() -> None:
    one_left = replace(make_post(a=2, q=1), id=1)
    full = replace(make_post(a=2, q=2), id=2)
    assert [view.post.id for view in search(FakeBoard(one_left, full), at(10))] == [1]


@pytest.mark.parametrize(
    "post",
    [
        make_post(status=ClaimStatus.EXPIRED),  # marked expired by a later write (ADR-004)
        make_post(kind=ClaimKind.BOOKING, status=ClaimStatus.CANCELED),  # Court Canceled
    ],
)
def test_a_post_without_a_court_is_not_listed(post: PostRecord) -> None:
    assert search(FakeBoard(post), at(10)) == []


def test_the_order_of_the_repository_is_kept_and_statuses_are_set() -> None:
    held = replace(make_post(), id=7)
    secured = replace(make_post(kind=ClaimKind.BOOKING), id=3)
    views = search(FakeBoard(held, secured), at(10))
    assert [view.post.id for view in views] == [7, 3]
    assert [view.state.court for view in views] == [
        PostCourtStatus.HELD,
        PostCourtStatus.COURT_SECURED,
    ]
    assert {view.state.recruitment for view in views} == {RecruitmentStatus.RECRUITING}


def test_an_empty_board_is_an_empty_list() -> None:
    # AC-36: the page shows "No matching sessions"; it is not an error.
    assert search(FakeBoard(), at(10)) == []


def test_only_the_host_sees_a_post_as_their_own() -> None:
    post = make_post()
    guest = search(FakeBoard(post), at(10))
    host = search(FakeBoard(post), at(10), Actor(post.host_id, Role.PLAYER))
    other = search(FakeBoard(post), at(10), Actor(uuid4(), Role.PLAYER))
    assert [v[0].is_host for v in (guest, host, other)] == [False, True, False]
