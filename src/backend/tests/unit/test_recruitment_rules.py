"""Recruitment post rules (FR-30-FR-35; BR-07, BR-10, BR-13, BR-17, BR-18, BR-19, BR-22;
AC-26, AC-27, AC-29-AC-34; NFR-03). Times are in Asia/Ho_Chi_Minh; CI runners stay on UTC.
"""

from dataclasses import replace
from datetime import date, datetime
from uuid import uuid4

import pytest

from app.domain.enums import ClaimKind, ClaimStatus, SkillLevel
from app.domain.errors import ImageTooLarge, InvalidInput, PostNotEditable, UnsupportedImageType
from app.domain.policy_parameters import DEFAULT_POLICY
from app.domain.recruitment import (
    MAX_IMAGE_BYTES,
    PostClaim,
    PostCourtStatus,
    PostDetails,
    PostImage,
    PostRecord,
    RecruitmentStatus,
    SkillRange,
    check_hold_window,
    court_status,
    hold_deadline,
    plan_edit,
    post_state,
    validate_images,
    validate_post_details,
)
from tests.unit.test_schedule_rules import at

JPEG = b"\xff\xd8\xff\xe0" + b"j" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 100

VALID = {
    "title": "Friday doubles",
    "description": "Doubles, rotate partners every game.",
    "skill_min": 3,
    "skill_max": 5,
    "host_group_headcount": 4,
    "additional_places": 2,
}


def field_codes(error: pytest.ExceptionInfo[InvalidInput]) -> dict[str, str]:
    return {f.field: f.code for f in error.value.fields}


def make_post(
    *,
    kind: ClaimKind = ClaimKind.TEMPORARY_HOLD,
    status: ClaimStatus = ClaimStatus.ACTIVE,
    expires: datetime | None = None,
    start: datetime | None = None,
    h: int = 4,
    a: int = 2,
    q: int = 0,
    skill: tuple[int, int] = (3, 5),
    booking_headcount: int | None = None,
) -> PostRecord:
    start = start or at(19)
    return PostRecord(
        id=1,
        host_id=uuid4(),
        host_name="Lan Anh",
        court_id=2,
        court_name="Court 2",
        claim=PostClaim(
            id=10,
            kind=kind,
            status=status,
            start=start,
            end=start.replace(hour=start.hour + 2),
            expires_at=None if kind is ClaimKind.BOOKING else (expires or at(13)),
        ),
        details=PostDetails(
            title="Friday doubles",
            description=None,
            skill=SkillRange(SkillLevel(skill[0]), SkillLevel(skill[1])),
            host_group_headcount=h,
            additional_places=a,
        ),
        approved_headcount=q,
        booking_headcount=booking_headcount,
        images=(PostImage(id=5, position=1, path="posts/a.jpg"),),
        created_at=at(10),
        updated_at=None,
    )


# --- BR-07 hold deadline --------------------------------------------------------------------


def test_ac26_the_deadline_is_six_hours_before_play_when_that_comes_first() -> None:
    # TC-04: a session on date D.
    assert hold_deadline(at(10), at(19), DEFAULT_POLICY) == at(13)


def test_ac26_the_deadline_on_d_plus_2_is_still_six_hours_before_play() -> None:
    # TC-04: on D + 2 at 15:00, start - C (09:00) comes before creation + H (10:00).
    session = at(15, day=date(2026, 12, 10))  # D + 2
    assert hold_deadline(at(10), session, DEFAULT_POLICY) == at(9, day=date(2026, 12, 10))


def test_ac26_the_deadline_is_48_hours_after_creation_when_that_comes_first() -> None:
    # TC-04: a session on D + 3.
    session = at(20, day=date(2026, 12, 11))  # D + 3
    assert hold_deadline(at(10), session, DEFAULT_POLICY) == at(10, day=date(2026, 12, 10))


@pytest.mark.parametrize(
    ("now", "accepted"),
    [
        (at(12, 30), True),  # AC-27a: deadline 13:00:00, exactly 30 minutes
        (at(12, 30, 1), False),  # AC-27b
        (at(13), False),  # the deadline is now
        (at(18), False),  # later than start - C: the deadline would be in the past
    ],
)
def test_ac27_the_hold_window_must_be_at_least_hmin(now: datetime, accepted: bool) -> None:
    # TC-05: 12:30:00 is accepted and 12:30:01 refused for a 19:00 session.
    if accepted:
        assert check_hold_window(now, at(19), DEFAULT_POLICY) == at(13)
    else:
        with pytest.raises(InvalidInput) as error:
            check_hold_window(now, at(19), DEFAULT_POLICY)
        assert field_codes(error) == {"start": "hold_window_too_short"}


# --- FR-30 post fields --------------------------------------------------------------------------


def test_valid_fields_are_trimmed() -> None:
    details = validate_post_details({**VALID, "title": "  Friday doubles ", "description": "  "})
    assert details.title == "Friday doubles"
    assert details.description is None  # an empty description is no description
    assert details.skill == SkillRange(SkillLevel.AVERAGE, SkillLevel.GOOD)
    assert (details.host_group_headcount, details.additional_places) == (4, 2)


@pytest.mark.parametrize(
    "overrides",
    [
        {"host_group_headcount": 4, "additional_places": 5},  # AC-27c, TC-28: N = 9
        {"title": "t"},  # TC-28
        {"title": "t" * 100},  # TC-28
        {"title": "ầ" * 100},  # characters, not bytes, as varchar(100) counts them
        {"description": "d" * 500},  # TC-28
        {"description": "Line 1\r\nLine 2\n\tend"},  # line breaks and tabs are text
        {"description": None},
        {"skill_min": 3, "skill_max": 3},  # a single level
        {"host_group_headcount": 1, "additional_places": 1},
        # N = h + a fits a smallint (the linked booking headcount h + q <= N, BR-18).
        {"host_group_headcount": 32_766, "additional_places": 1},
        {"host_group_headcount": 1, "additional_places": 32_766},
    ],
)
def test_boundary_values_are_accepted(overrides: dict[str, object]) -> None:
    validate_post_details({**VALID, **overrides})


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"additional_places": 0}, {"additional_places": "out_of_range"}),  # AC-27d, TC-37
        ({"host_group_headcount": 0}, {"host_group_headcount": "out_of_range"}),  # TC-37
        ({"skill_min": 5, "skill_max": 3}, {"skill_min": "above_skill_max"}),  # AC-27e, TC-30
        ({"title": ""}, {"title": "required"}),  # AC-27g, TC-27
        ({"title": "   "}, {"title": "required"}),
        ({"title": "t" * 101}, {"title": "too_long"}),  # AC-27g, TC-27
        ({"description": "d" * 501}, {"description": "too_long"}),  # AC-27g, TC-27
        # PostgreSQL cannot store NUL; other control characters are not text either.
        ({"title": "Friday\x00doubles"}, {"title": "invalid_characters"}),
        ({"title": "Friday\ndoubles"}, {"title": "invalid_characters"}),  # one line
        ({"title": "Friday\x7fdoubles"}, {"title": "invalid_characters"}),
        ({"description": "Bring\x00water"}, {"description": "invalid_characters"}),
        ({"description": "Bring\x1b[31mwater"}, {"description": "invalid_characters"}),
        ({"skill_min": 0}, {"skill_min": "out_of_range"}),
        ({"skill_max": 6}, {"skill_max": "out_of_range"}),
        ({"skill_min": True}, {"skill_min": "out_of_range"}),
        ({"additional_places": 32_768}, {"additional_places": "out_of_range"}),
        # N = 32,768 does not fit a smallint (BR-18: booking headcount h + q).
        (
            {"host_group_headcount": 32_767, "additional_places": 1},
            {"additional_places": "total_out_of_range"},
        ),
        (
            {"host_group_headcount": 1, "additional_places": 32_767},
            {"additional_places": "total_out_of_range"},
        ),
        ({"host_group_headcount": True}, {"host_group_headcount": "out_of_range"}),
        ({"title": None, "skill_max": None}, {"title": "required", "skill_max": "required"}),
    ],
)
def test_each_invalid_field_is_reported_on_that_field(
    overrides: dict[str, object], expected: dict[str, str]
) -> None:
    with pytest.raises(InvalidInput) as error:
        validate_post_details({**VALID, **overrides})
    assert field_codes(error) == expected


# TC-28 / TC-27 (FR-30, AC-27g): multipart/form-data sends a textarea line break as CR LF; it is
# one character of the description and is stored as LF. 500 characters pass, 501 do not.
@pytest.mark.parametrize("line_break", ["\r\n", "\r", "\n"])
def test_tc27_a_line_break_counts_as_one_character(line_break: str) -> None:
    text = "d" * 250 + line_break + "d" * 249  # 500 characters
    details = validate_post_details({**VALID, "description": text})
    assert details.description == "d" * 250 + "\n" + "d" * 249

    with pytest.raises(InvalidInput) as error:
        validate_post_details({**VALID, "description": text + "d"})  # 501 characters
    assert field_codes(error) == {"description": "too_long"}


def test_every_missing_field_is_reported_at_once() -> None:
    with pytest.raises(InvalidInput) as error:
        validate_post_details({})
    assert set(field_codes(error)) == {
        "title",
        "skill_min",
        "skill_max",
        "host_group_headcount",
        "additional_places",
    }


# --- BR-17 / NFR-03 images ----------------------------------------------------------------------


def test_jpeg_and_png_are_recognised_by_their_bytes() -> None:
    images = validate_images([JPEG, PNG])
    assert [(i.content_type, i.extension) for i in images] == [
        ("image/jpeg", "jpg"),
        ("image/png", "png"),
    ]
    assert validate_images([]) == []


@pytest.mark.parametrize("size", [MAX_IMAGE_BYTES - 1, MAX_IMAGE_BYTES])  # TC-11
def test_images_up_to_5_mb_are_accepted(size: int) -> None:
    data = PNG + b"x" * (size - len(PNG))
    assert len(validate_images([data])[0].data) == size


def test_an_image_one_byte_over_5_mb_is_too_large() -> None:
    # TC-11: 5,242,881 bytes.
    with pytest.raises(ImageTooLarge):
        validate_images([JPEG + b"x" * (MAX_IMAGE_BYTES + 1 - len(JPEG))])


@pytest.mark.parametrize(
    "data",
    [
        b"GIF89a" + b"g" * 50,  # AC-27f
        b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"w" * 50,
        b"%PDF-1.7\n" + b"d" * 50,
        b"",
        b"\xff\xd8",  # a truncated JPEG signature
    ],
)
def test_other_files_are_unsupported(data: bytes) -> None:
    # TC-12: GIF, WebP and PDF.
    with pytest.raises(UnsupportedImageType):
        validate_images([data])


@pytest.mark.parametrize(("kept", "added"), [(0, 4), (2, 2), (3, 1)])
def test_a_post_has_at_most_three_images(kept: int, added: int) -> None:
    # TC-12: a fourth image, also when editing (FR-35).
    with pytest.raises(InvalidInput) as error:
        validate_images([PNG] * added, kept=kept)
    assert field_codes(error) == {"images": "too_many"}


def test_images_may_fill_up_to_three_with_kept_ones() -> None:
    assert len(validate_images([PNG], kept=2)) == 1


# --- BR-19 statuses ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("post", "now", "court", "recruitment"),
    [
        (make_post(), at(10), PostCourtStatus.HELD, RecruitmentStatus.RECRUITING),
        # AC-29 / AC-08: at the deadline the hold no longer counts, without a background job.
        (make_post(), at(12, 59, 59), PostCourtStatus.HELD, RecruitmentStatus.RECRUITING),
        (make_post(), at(13), PostCourtStatus.HOLD_EXPIRED, RecruitmentStatus.CLOSED),
        (
            make_post(status=ClaimStatus.EXPIRED),
            at(10),
            PostCourtStatus.HOLD_EXPIRED,
            RecruitmentStatus.CLOSED,
        ),
        (make_post(q=2), at(10), PostCourtStatus.HELD, RecruitmentStatus.FULL),  # AC-39
        (
            make_post(kind=ClaimKind.BOOKING, booking_headcount=6),
            at(15),
            PostCourtStatus.COURT_SECURED,
            RecruitmentStatus.RECRUITING,
        ),
        (
            make_post(kind=ClaimKind.BOOKING, status=ClaimStatus.CANCELED, q=2),
            at(15),
            PostCourtStatus.COURT_CANCELED,  # AC-17: Closed, not Full
            RecruitmentStatus.CLOSED,
        ),
        (
            make_post(kind=ClaimKind.BOOKING),
            at(19),  # play starts
            PostCourtStatus.COURT_SECURED,
            RecruitmentStatus.CLOSED,
        ),
    ],
)
def test_statuses_follow_the_facts_and_server_time(
    post: PostRecord, now: datetime, court: PostCourtStatus, recruitment: RecruitmentStatus
) -> None:
    state = post_state(post, now)
    assert (state.court, state.recruitment) == (court, recruitment)


def test_n_and_r_follow_h_a_and_q() -> None:
    post = make_post(h=4, a=5, q=2)
    assert (post.planned_total, post.remaining) == (9, 3)


def test_an_active_hold_without_a_deadline_is_not_valid() -> None:
    claim = replace(make_post().claim, expires_at=None)
    assert court_status(claim, at(10)) is PostCourtStatus.HOLD_EXPIRED


def test_a_skill_range_cannot_be_reversed() -> None:
    with pytest.raises(ValueError, match="lowest level"):
        SkillRange(SkillLevel.GOOD, SkillLevel.AVERAGE)


# --- BR-22 editing ----------------------------------------------------------------------------


def test_ac31_more_places_and_unchanged_range() -> None:
    # TC-88: the host increases the recruitment target.
    plan = plan_edit(make_post(h=4, a=2, q=1), {"additional_places": 3}, at(10))
    assert plan.changed
    assert plan.details.additional_places == 3
    assert plan.invalidate_outside is None
    assert plan.invalidate_all_pending is False  # r = 2
    assert plan.booking_headcount is None


def test_nothing_sent_changes_nothing() -> None:
    plan = plan_edit(make_post(), {}, at(10))
    assert plan.changed is False and plan.invalidate_outside is None


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"additional_places": 0}, {"additional_places": "out_of_range"}),  # AC-32: a < q
        ({"additional_places": 1}, {"additional_places": "below_approved"}),  # AC-32
        ({"host_group_headcount": 0}, {"host_group_headcount": "out_of_range"}),  # AC-32
        ({"skill_min": 5, "skill_max": 4}, {"skill_min": "above_skill_max"}),
        ({"title": ""}, {"title": "required"}),
        # h + a above 32,767 (h = 4): h + q of a linked booking could not be stored (BR-18).
        ({"additional_places": 32_764}, {"additional_places": "total_out_of_range"}),
        # 501 characters, the line break counted once (FR-30).
        ({"description": "d" * 250 + "\r\n" + "d" * 250}, {"description": "too_long"}),
    ],
)
def test_ac32_invalid_edits_are_rejected(
    changes: dict[str, object], expected: dict[str, str]
) -> None:
    # TC-56: an edit that breaks a rule is rejected as a whole.
    with pytest.raises(InvalidInput) as error:
        plan_edit(make_post(q=2), changes, at(10))
    assert field_codes(error) == expected


@pytest.mark.parametrize(
    ("post", "now"),
    [
        (make_post(status=ClaimStatus.EXPIRED), at(10)),  # AC-32: Closed (hold expired)
        (make_post(), at(13)),  # the deadline has passed
        (make_post(kind=ClaimKind.BOOKING, status=ClaimStatus.CANCELED), at(10)),
        (make_post(kind=ClaimKind.BOOKING), at(19)),  # play has started
    ],
)
def test_a_closed_post_cannot_be_edited(post: PostRecord, now: datetime) -> None:
    with pytest.raises(PostNotEditable):
        plan_edit(post, {"title": "Another title"}, now)


def test_ac33_a_narrower_range_invalidates_pending_requests_outside_it() -> None:
    # TC-57
    plan = plan_edit(make_post(skill=(3, 5)), {"skill_min": 4}, at(10))
    assert plan.invalidate_outside == SkillRange(SkillLevel.ABOVE_AVERAGE, SkillLevel.GOOD)


def test_ac34_a_full_post_reopens_when_places_increase() -> None:
    # TC-88 (AC-34)
    post = make_post(h=4, a=2, q=2)
    assert post_state(post, at(10)).recruitment is RecruitmentStatus.FULL
    plan = plan_edit(post, {"additional_places": 3}, at(10))
    assert plan.invalidate_all_pending is False  # r = 1: Recruiting; Invalid stays Invalid


def test_fr46_an_edit_that_fills_the_post_invalidates_every_pending_request() -> None:
    plan = plan_edit(make_post(a=3, q=2), {"additional_places": 2}, at(10))
    assert plan.invalidate_all_pending is True


@pytest.mark.parametrize(
    ("booking", "h", "expected"),
    [
        (6, 6, 8),  # BR-18: h + q = 6 + 2 > p = 6
        (9, 6, None),  # p stays when it is already enough
        (6, 4, None),
    ],
)
def test_br18_the_linked_booking_headcount_follows_h_plus_q(
    booking: int, h: int, expected: int | None
) -> None:
    post = make_post(kind=ClaimKind.BOOKING, h=4, a=3, q=2, booking_headcount=booking)
    plan = plan_edit(post, {"host_group_headcount": h}, at(10))
    assert plan.booking_headcount == expected


def test_br18_the_largest_total_still_fits_the_linked_booking() -> None:
    post = make_post(kind=ClaimKind.BOOKING, h=4, a=3, q=1, booking_headcount=5)
    plan = plan_edit(post, {"host_group_headcount": 32_764}, at(10))  # N = 32,767
    assert plan.booking_headcount == 32_765  # h + q


def test_an_edit_counts_and_stores_a_line_break_as_one_character() -> None:
    text = "d" * 250 + "\r\n" + "d" * 249  # 500 characters as the browser sends them
    plan = plan_edit(make_post(), {"description": text}, at(10))
    assert plan.details.description == "d" * 250 + "\n" + "d" * 249


def test_only_post_fields_can_be_edited() -> None:
    with pytest.raises(ValueError, match="not editable"):
        plan_edit(make_post(), {"court_id": 3}, at(10))
