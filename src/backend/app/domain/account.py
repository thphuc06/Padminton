"""Account (C1): registration and profile rules (FR-01, FR-02, FR-06; BR-13; UC-01, UC-13).

Validation collects every field error at once, so the client can show each error beside its
field (AC-02, UC-01 E1). Limits match the database (user_profiles: display_name varchar(50),
phone varchar(20), skill_level 1-5) and Supabase Auth (bcrypt accepts at most 72 bytes).
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums import Role, SkillLevel
from app.domain.errors import FieldError, InvalidInput

DISPLAY_NAME_MAX = 50
PHONE_MAX = 20
EMAIL_MAX = 254
PASSWORD_MIN = 8
PASSWORD_MAX_BYTES = 72

# Deliberately simple: one "@", no spaces, a dot in the domain. Supabase Auth checks again.
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# FR-01 "letters and digits", the same classes as the Supabase "letters_digits" setting.
_LETTER = re.compile(r"[A-Za-z]")
_DIGIT = re.compile(r"[0-9]")  # not \d, which also matches non-ASCII digits

_LETTERS_DIGITS_RULE = "Password must have at least 8 characters with letters and digits."
_DISPLAY_NAME_RULE = "Enter a display name of 1-50 characters."
_SKILL_RULE = "Select a skill level from 1 (Weak) to 5 (Good)."
_PHONE_TOO_LONG = f"Phone number must have at most {PHONE_MAX} characters."


@dataclass(frozen=True)
class Registration:
    """A validated FR-01/FR-02 registration. The role is not part of it: it is always player."""

    email: str
    password: str
    display_name: str
    phone: str
    skill_level: SkillLevel


@dataclass(frozen=True)
class ProfileChanges:
    """Validated FR-06 changes. None means "leave unchanged"; both None means nothing to save."""

    phone: str | None = None
    skill_level: SkillLevel | None = None

    @property
    def is_empty(self) -> bool:
        return self.phone is None and self.skill_level is None


@dataclass(frozen=True)
class AccountProfile:
    """The application profile (user_profiles) plus the e-mail of the Supabase identity."""

    account_id: UUID
    email: str
    display_name: str
    role: Role
    phone: str | None
    skill_level: SkillLevel | None
    created_at: datetime


def _clean(value: object) -> str | None:
    """Trim a text input; None or a non-string counts as missing."""
    return value.strip() if isinstance(value, str) else None


def _check_email(value: object, errors: list[FieldError]) -> str:
    email = (_clean(value) or "").lower()
    if not email:
        errors.append(FieldError("email", "required", "Enter your email address."))
    elif len(email) > EMAIL_MAX or not _EMAIL.match(email):
        errors.append(FieldError("email", "invalid_format", "Enter a valid email address."))
    return email


def _check_password(value: object, errors: list[FieldError]) -> str:
    # Passwords are never trimmed: spaces are part of the secret.
    password = value if isinstance(value, str) else ""
    if not password:
        errors.append(FieldError("password", "required", _LETTERS_DIGITS_RULE))
    elif len(password) < PASSWORD_MIN:
        errors.append(FieldError("password", "too_short", _LETTERS_DIGITS_RULE))
    elif not (_LETTER.search(password) and _DIGIT.search(password)):
        errors.append(FieldError("password", "letters_and_digits_required", _LETTERS_DIGITS_RULE))
    elif len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        errors.append(
            FieldError("password", "too_long", "Password must have at most 72 characters.")
        )
    return password


def _check_display_name(value: object, errors: list[FieldError]) -> str:
    name = _clean(value) or ""
    if not name:
        errors.append(FieldError("display_name", "required", _DISPLAY_NAME_RULE))
    elif len(name) > DISPLAY_NAME_MAX:
        errors.append(FieldError("display_name", "too_long", _DISPLAY_NAME_RULE))
    return name


def _check_phone(value: object, errors: list[FieldError]) -> str:
    # PA2 sets no national format, OTP or uniqueness for phone numbers (PA3 4.2.5).
    phone = _clean(value) or ""
    if not phone:
        errors.append(FieldError("phone", "required", "Enter a contact phone number."))
    elif len(phone) > PHONE_MAX:
        errors.append(FieldError("phone", "too_long", _PHONE_TOO_LONG))
    return phone


def _check_skill(value: object, errors: list[FieldError]) -> SkillLevel | None:
    if value is None:
        errors.append(FieldError("skill_level", "required", "Select a skill level."))
        return None
    # bool is a subclass of int; True must not be accepted as level 1.
    if isinstance(value, bool) or not isinstance(value, int) or value not in SkillLevel:
        errors.append(FieldError("skill_level", "out_of_range", _SKILL_RULE))
        return None
    return SkillLevel(value)


def validate_registration(
    *,
    email: object,
    password: object,
    display_name: object,
    phone: object,
    skill_level: object,
) -> Registration:
    """Validate a registration form (FR-01, FR-02). Raises InvalidInput with every field error."""
    errors: list[FieldError] = []
    registration_email = _check_email(email, errors)
    registration_password = _check_password(password, errors)
    registration_name = _check_display_name(display_name, errors)
    registration_phone = _check_phone(phone, errors)
    registration_skill = _check_skill(skill_level, errors)
    if errors or registration_skill is None:
        raise InvalidInput(errors)
    return Registration(
        email=registration_email,
        password=registration_password,
        display_name=registration_name,
        phone=registration_phone,
        skill_level=registration_skill,
    )


def validate_profile_changes(changes: Mapping[str, object]) -> ProfileChanges:
    """Validate an FR-06 profile update.

    Only the keys present in `changes` are updated; a present key must hold a valid value
    (an empty or null phone is rejected, AC-52). Unknown keys never reach this function: the
    API rejects them, so a role cannot be changed through the profile (NFR-11).
    """
    errors: list[FieldError] = []
    phone = _check_phone(changes["phone"], errors) if "phone" in changes else None
    skill = _check_skill(changes["skill_level"], errors) if "skill_level" in changes else None
    if errors:
        raise InvalidInput(errors)
    return ProfileChanges(phone=phone, skill_level=skill)
