"""Recruitment posts and their court holds (C5 RecruitmentPost; F06: UC-08, UC-18; FR-30-FR-35;
BR-07, BR-09, BR-10, BR-13, BR-17, BR-18, BR-19, BR-22).

Rules without HTTP or SQL: the hold deadline, the post fields, the image files, the court and
recruitment statuses (derived from facts and server time, never stored, PA3 Section 5.2.5) and
what an edit may change.
"""

import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from app.domain.enums import ClaimKind, ClaimStatus, SkillLevel
from app.domain.errors import (
    FieldError,
    ImageTooLarge,
    InvalidInput,
    PostNotEditable,
    UnsupportedImageType,
)
from app.domain.policy_parameters import PolicyParameters

TITLE_MAX = 100  # FR-30
DESCRIPTION_MAX = 500  # FR-30
MAX_IMAGES = 3  # BR-17
MAX_IMAGE_BYTES = 5_242_880  # BR-17, NFR-03: 5 MB
# h and a have no business maximum (SRS); they must fit the smallint columns of the schema, and
# so must N = h + a, which bounds the headcount h + q of a linked booking (BR-18).
HEADCOUNT_MAX = 32_767

# The fields of a post that a host enters and may edit (UC-08 step 1, UC-18 step 1).
POST_FIELDS = (
    "title",
    "description",
    "skill_min",
    "skill_max",
    "host_group_headcount",
    "additional_places",
)


class PostCourtStatus(StrEnum):
    """Court status of a post (SRS Table 5.3b, PA3 Figure 4.5e)."""

    HELD = "held"  # valid hold: the court is not booked yet (FR-32)
    COURT_SECURED = "court_secured"  # the hold became a booking through F09
    HOLD_EXPIRED = "hold_expired"  # the hold reached its deadline unconverted (BR-08)
    COURT_CANCELED = "court_canceled"  # the linked booking was canceled (FR-21)


class RecruitmentStatus(StrEnum):
    """Recruitment status of a post (BR-19)."""

    RECRUITING = "recruiting"
    FULL = "full"
    CLOSED = "closed"


@dataclass(frozen=True)
class SkillRange:
    """An inclusive range of the BR-13 scale."""

    low: SkillLevel
    high: SkillLevel

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError("the lowest level cannot be above the highest level")


@dataclass(frozen=True)
class PostDetails:
    """What the host enters: title, description, accepted skill range, h and a (FR-30)."""

    title: str
    description: str | None
    skill: SkillRange
    host_group_headcount: int  # h, including the host (BR-10)
    additional_places: int  # a, the places to fill (BR-10)


@dataclass(frozen=True)
class PostClaim:
    """The post's claim: its hold, or the linked booking after F09 (PA3 C5, claimId)."""

    id: int
    kind: ClaimKind
    status: ClaimStatus
    start: datetime
    end: datetime
    expires_at: datetime | None


@dataclass(frozen=True)
class PostImage:
    id: int
    position: int  # 1-3
    path: str  # object path in the post-images bucket


@dataclass(frozen=True)
class PostRecord:
    """A stored post with its claim, court, host name, images and linked booking headcount."""

    id: int
    host_id: UUID
    host_name: str
    court_id: int
    court_name: str
    claim: PostClaim
    details: PostDetails
    approved_headcount: int  # q (BR-10)
    booking_headcount: int | None  # p of the linked booking (F09), if any (BR-18)
    images: tuple[PostImage, ...]
    created_at: datetime
    updated_at: datetime | None

    @property
    def planned_total(self) -> int:
        """N = h + a (BR-10)."""
        return self.details.host_group_headcount + self.details.additional_places

    @property
    def remaining(self) -> int:
        """r = a - q (BR-10)."""
        return self.details.additional_places - self.approved_headcount


@dataclass(frozen=True)
class PostState:
    court: PostCourtStatus
    recruitment: RecruitmentStatus


# --- Hold deadline (BR-07) ----------------------------------------------------------------------


def hold_deadline(now: datetime, start: datetime, parameters: PolicyParameters) -> datetime:
    """min(creation time + H, start time - C): never later than the cancellation deadline."""
    return min(now + parameters.max_hold_duration, start - parameters.cancellation_cutoff)


def check_hold_window(now: datetime, start: datetime, parameters: PolicyParameters) -> datetime:
    """The hold deadline, if at least Hmin of hold time remains (BR-07, AC-27a/b, UC-08 E2).

    With C = 6 hours and Hmin = 30 minutes, a post must be created no later than 6 hours 30
    minutes before play: 12:30:00 for a 19:00 session is accepted, 12:30:01 is rejected.
    """
    deadline = hold_deadline(now, start, parameters)
    if deadline - now < parameters.min_hold_duration:
        minutes = int(parameters.min_hold_duration / timedelta(minutes=1))
        raise InvalidInput(
            [
                FieldError(
                    "start",
                    "hold_window_too_short",
                    f"The court can be held for less than {minutes} minutes before the "
                    "cancellation deadline; choose a later session.",
                )
            ]
        )
    return deadline


# --- Statuses (BR-19, derived on every read, PA3 Section 5.2.5) ----------------------------------


def court_status(claim: PostClaim, now: datetime) -> PostCourtStatus:
    if claim.kind is ClaimKind.BOOKING:
        if claim.status is ClaimStatus.ACTIVE:
            return PostCourtStatus.COURT_SECURED
        return PostCourtStatus.COURT_CANCELED
    # A hold: valid while active and server time < deadline (BR-07, BR-08).
    valid = (
        claim.status is ClaimStatus.ACTIVE
        and claim.expires_at is not None
        and now < claim.expires_at
    )
    return PostCourtStatus.HELD if valid else PostCourtStatus.HOLD_EXPIRED


def post_state(post: PostRecord, now: datetime) -> PostState:
    """Court status first; Closed takes precedence over Full (PA3 C5 refreshState)."""
    court = court_status(post.claim, now)
    if court in (PostCourtStatus.HOLD_EXPIRED, PostCourtStatus.COURT_CANCELED) or (
        now >= post.claim.start
    ):
        recruitment = RecruitmentStatus.CLOSED
    elif post.remaining == 0:
        recruitment = RecruitmentStatus.FULL
    else:
        recruitment = RecruitmentStatus.RECRUITING
    return PostState(court=court, recruitment=recruitment)


# --- Post fields (FR-30, BR-10, BR-13) ----------------------------------------------------------


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) else None


def _normalize_line_breaks(value: object) -> object:
    """CR LF and CR as LF: multipart/form-data sends a textarea line break as CR LF (two
    characters), but it is one character of the description (FR-30)."""
    return value.replace("\r\n", "\n").replace("\r", "\n") if isinstance(value, str) else value


def _has_control_characters(text: str, allowed: str = "") -> bool:
    """Control characters (Unicode Cc) other than `allowed`; PostgreSQL cannot even store NUL."""
    return any(unicodedata.category(char) == "Cc" and char not in allowed for char in text)


def _level(value: object, field: str, errors: list[FieldError]) -> SkillLevel | None:
    if value is None:
        errors.append(FieldError(field, "required", "Select a skill level."))
        return None
    # bool is a subclass of int; True must not be accepted as level 1.
    if isinstance(value, bool) or not isinstance(value, int) or value not in SkillLevel:
        errors.append(
            FieldError(field, "out_of_range", "Select a skill level from 1 (Weak) to 5 (Good).")
        )
        return None
    return SkillLevel(value)


def _headcount(value: object, field: str, errors: list[FieldError]) -> int | None:
    if value is None:
        errors.append(FieldError(field, "required", "Enter a whole number of at least 1."))
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= HEADCOUNT_MAX:
        errors.append(FieldError(field, "out_of_range", "Enter a whole number of at least 1."))
        return None
    return value


def validate_post_details(values: Mapping[str, object]) -> PostDetails:
    """Validate every field of a post and report all errors at once (AC-27c-g, UC-08 E1)."""
    errors: list[FieldError] = []

    title = _text(values.get("title")) or ""
    if not title:
        errors.append(FieldError("title", "required", "Enter a title of 1-100 characters."))
    elif len(title) > TITLE_MAX:
        errors.append(FieldError("title", "too_long", "The title has at most 100 characters."))
    elif _has_control_characters(title):  # one line of text
        errors.append(
            FieldError(
                "title", "invalid_characters", "The title cannot contain control characters."
            )
        )

    # Empty means no description. Counted and stored with LF line breaks.
    description = _text(_normalize_line_breaks(values.get("description"))) or None
    if description is not None and len(description) > DESCRIPTION_MAX:
        errors.append(
            FieldError("description", "too_long", "The description has at most 500 characters.")
        )
    elif description is not None and _has_control_characters(description, allowed="\n\t"):
        errors.append(
            FieldError(
                "description",
                "invalid_characters",
                "The description can contain line breaks but no other control characters.",
            )
        )

    low = _level(values.get("skill_min"), "skill_min", errors)
    high = _level(values.get("skill_max"), "skill_max", errors)
    if low is not None and high is not None and low > high:
        errors.append(
            FieldError(
                "skill_min",
                "above_skill_max",
                "The lowest level cannot be above the highest level.",
            )
        )

    host_group = _headcount(values.get("host_group_headcount"), "host_group_headcount", errors)
    places = _headcount(values.get("additional_places"), "additional_places", errors)
    # N = h + a must fit a smallint too: the linked booking headcount becomes h + q with q <= a
    # (BR-18), so a larger total would fail in the database instead of being a field error.
    if host_group is not None and places is not None and host_group + places > HEADCOUNT_MAX:
        errors.append(
            FieldError(
                "additional_places",
                "total_out_of_range",
                "Your group and the places to fill can be at most 32,767 people in total.",
            )
        )

    if errors or low is None or high is None or host_group is None or places is None:
        raise InvalidInput(errors)
    return PostDetails(
        title=title,
        description=description,
        skill=SkillRange(low, high),
        host_group_headcount=host_group,
        additional_places=places,
    )


# --- Images (BR-17, NFR-03) ---------------------------------------------------------------------


@dataclass(frozen=True)
class ImageFile:
    """A checked image: its bytes and the type read from the bytes themselves."""

    data: bytes
    content_type: str  # image/jpeg or image/png, as allowed by post_images and the bucket
    extension: str


_SIGNATURES = (
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
)


def validate_images(files: Sequence[bytes], *, kept: int = 0) -> list[ImageFile]:
    """Check images before anything is written to storage (NFR-03).

    `kept` is the number of images the post keeps (0 for a new post). The type is read from
    the file's first bytes, not from the name or the declared content type.
    """
    if kept + len(files) > MAX_IMAGES:
        raise InvalidInput([FieldError("images", "too_many", "A post has at most three images.")])
    checked: list[ImageFile] = []
    for data in files:
        if len(data) > MAX_IMAGE_BYTES:
            raise ImageTooLarge("Use a JPG or PNG image of up to 5 MB.")
        match = next((s for s in _SIGNATURES if data.startswith(s[0])), None)
        if match is None:
            raise UnsupportedImageType("Use a JPG or PNG image of up to 5 MB.")
        checked.append(ImageFile(data=data, content_type=match[1], extension=match[2]))
    return checked


# --- Editing (BR-22, BR-18, FR-35, FR-46) -------------------------------------------------------


@dataclass(frozen=True)
class EditPlan:
    details: PostDetails
    changed: bool
    # Pending requests whose stored skill or group range falls outside this range become
    # Invalid (BR-22); None when the accepted range did not change.
    invalidate_outside: SkillRange | None
    # r = 0 after the edit: the post is Full and every Pending request becomes Invalid (FR-46).
    invalidate_all_pending: bool
    # New headcount p of the linked booking, max(p, h + q) (BR-18); None if unchanged.
    booking_headcount: int | None


def plan_edit(post: PostRecord, changes: Mapping[str, object], now: datetime) -> EditPlan:
    """What an edit by the host changes; rejects edits that BR-22 forbids.

    Only Recruiting or Full posts whose court is held or secured can be edited before play
    starts. The court, time and hold deadline are not fields of a post, so they cannot change.
    """
    state = post_state(post, now)
    if state.recruitment is RecruitmentStatus.CLOSED:
        raise PostNotEditable("This post is closed and can no longer be edited.")

    current: dict[str, object] = {
        "title": post.details.title,
        "description": post.details.description,
        "skill_min": int(post.details.skill.low),
        "skill_max": int(post.details.skill.high),
        "host_group_headcount": post.details.host_group_headcount,
        "additional_places": post.details.additional_places,
    }
    unknown = set(changes) - set(POST_FIELDS)
    if unknown:  # the API forbids other fields; this guards other callers
        raise ValueError(f"not editable: {sorted(unknown)}")
    details = validate_post_details({**current, **changes})

    approved = post.approved_headcount
    if details.additional_places < approved:
        raise InvalidInput(
            [
                FieldError(
                    "additional_places",
                    "below_approved",
                    "Approved participants cannot be removed: places must stay at least "
                    f"{approved}.",
                )
            ]
        )

    skill_changed = details.skill != post.details.skill
    booking_headcount = None
    if state.court is PostCourtStatus.COURT_SECURED and post.booking_headcount is not None:
        needed = details.host_group_headcount + approved
        if needed > post.booking_headcount:
            booking_headcount = needed

    return EditPlan(
        details=details,
        changed=details != post.details,
        invalidate_outside=details.skill if skill_changed else None,
        invalidate_all_pending=details.additional_places - approved == 0,
        booking_headcount=booking_headcount,
    )
