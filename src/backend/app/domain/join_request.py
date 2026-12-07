"""Join request validation and status rules (UC-10, UC-11)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums import JoinRequestStatus, SkillLevel
from app.domain.errors import Conflict, FieldError, InvalidInput
from app.domain.recruitment import PostRecord, RecruitmentStatus, SkillRange, post_state

MESSAGE_MAX = 200


class RecruitmentUnavailable(Conflict):
    code = "recruitment_unavailable"


class RequestExists(Conflict):
    code = "join_request_exists"


class ReapplicationDenied(Conflict):
    code = "join_request_rejected"


class InsufficientPlaces(Conflict):
    code = "insufficient_places"


@dataclass(frozen=True)
class JoinDetails:
    group_size: int
    skill_snapshot: SkillLevel
    group_skill: SkillRange
    message: str | None


@dataclass(frozen=True)
class JoinRequest:
    id: int
    post: PostRecord
    requester_id: UUID
    requester_name: str
    details: JoinDetails
    status: JoinRequestStatus
    created_at: datetime
    decided_at: datetime | None
    contact_phone: str | None


def skill_eligible(snapshot: SkillLevel, group: SkillRange, accepted: SkillRange) -> bool:
    return accepted.low <= snapshot <= accepted.high and (
        accepted.low <= group.low <= group.high <= accepted.high
    )


def validate_join(
    post: PostRecord,
    snapshot: SkillLevel,
    group_size: int,
    low: SkillLevel | None,
    high: SkillLevel | None,
    message: str | None,
) -> JoinDetails:
    if type(group_size) is not int or not 1 <= group_size <= post.remaining:
        raise InvalidInput(
            [
                FieldError(
                    "group_size", "invalid_group_size", "Enter a group size within the places left."
                )
            ]
        )
    if low is None and high is None:
        low = high = snapshot
    if low is None or high is None or low > high or (group_size == 1 and low != high):
        raise InvalidInput(
            [FieldError("group_skill_min", "invalid_group_skill", "Enter a valid skill range.")]
        )
    group = SkillRange(low, high)
    if not skill_eligible(snapshot, group, post.details.skill):
        raise InvalidInput(
            [
                FieldError(
                    "group_skill_min", "join_skill_outside", "Skill is outside the accepted range."
                )
            ]
        )
    if message is not None:
        message = message.replace("\r\n", "\n").replace("\r", "\n")
        if len(message) > MESSAGE_MAX:
            raise InvalidInput(
                [FieldError("message", "join_message_too_long", "Use at most 200 characters.")]
            )
        if "\0" in message:
            raise InvalidInput(
                [
                    FieldError(
                        "message",
                        "join_message_invalid",
                        "The message contains an invalid character.",
                    )
                ]
            )
    cleaned = message.strip() if message else None
    return JoinDetails(group_size, snapshot, group, cleaned or None)


def visible_status(request: JoinRequest, now: datetime) -> JoinRequestStatus:
    """Pending requests expire with their post even before a write materializes that status."""
    if request.status is not JoinRequestStatus.PENDING:
        return request.status
    if post_state(request.post, now).recruitment is not RecruitmentStatus.RECRUITING:
        return JoinRequestStatus.INVALID
    details = request.details
    if not skill_eligible(details.skill_snapshot, details.group_skill, request.post.details.skill):
        return JoinRequestStatus.INVALID
    return JoinRequestStatus.PENDING
