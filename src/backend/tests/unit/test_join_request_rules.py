"""UC-10 field rules and request expiry independent of the database."""

from dataclasses import replace
from uuid import uuid4

import pytest

from app.domain.enums import JoinRequestStatus, SkillLevel
from app.domain.errors import InvalidInput
from app.domain.join_request import JoinRequest, validate_join, visible_status
from app.domain.recruitment import SkillRange
from tests.unit.test_recruitment_rules import make_post
from tests.unit.test_schedule_rules import at


def test_missing_group_skill_snapshots_current_profile_skill():
    post = make_post()
    details = validate_join(post, SkillLevel.AVERAGE, 2, None, None, " Doubles ")
    assert details.skill_snapshot is SkillLevel.AVERAGE
    assert details.group_skill == SkillRange(SkillLevel.AVERAGE, SkillLevel.AVERAGE)
    assert details.message == "Doubles"


def test_profile_skill_must_match_even_with_eligible_group_skill():
    post = make_post()
    with pytest.raises(InvalidInput) as error:
        validate_join(post, SkillLevel.BELOW_AVERAGE, 2, SkillLevel.AVERAGE, SkillLevel.GOOD, None)
    assert error.value.fields[0].code == "join_skill_outside"


def test_read_derives_expiry_and_preserves_an_approved_request():
    post = make_post()
    request = JoinRequest(
        1,
        post,
        uuid4(),
        "Player",
        validate_join(post, SkillLevel.AVERAGE, 1, None, None, None),
        JoinRequestStatus.PENDING,
        at(10),
        None,
        None,
    )
    assert visible_status(request, at(12)) is JoinRequestStatus.PENDING
    assert visible_status(request, at(13)) is JoinRequestStatus.INVALID
    approved = replace(request, status=JoinRequestStatus.APPROVED)
    assert visible_status(approved, at(13)) is JoinRequestStatus.APPROVED


def test_read_checks_submitted_snapshot_and_group_range_after_an_edit():
    post = make_post()
    request = JoinRequest(
        1,
        post,
        uuid4(),
        "Player",
        validate_join(post, SkillLevel.AVERAGE, 2, SkillLevel.AVERAGE, SkillLevel.GOOD, None),
        JoinRequestStatus.PENDING,
        at(10),
        None,
        None,
    )
    narrow = replace(
        post,
        details=replace(
            post.details,
            skill=SkillRange(
                SkillLevel.AVERAGE,
                SkillLevel.ABOVE_AVERAGE,
            ),
        ),
    )
    assert visible_status(replace(request, post=narrow), at(12)) is JoinRequestStatus.INVALID
