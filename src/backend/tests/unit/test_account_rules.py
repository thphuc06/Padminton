"""Registration and profile rules (FR-01, FR-02, FR-06; AC-01, AC-02, AC-52).

Boundaries of AC-02: 7 vs 8 password characters, 50 vs 51 name characters, empty phone,
missing skill, plus skill 0/6 and a boolean.
"""

import pytest

from app.domain.account import validate_profile_changes, validate_registration
from app.domain.enums import SkillLevel
from app.domain.errors import InvalidInput

VALID = {
    "email": "lan.anh@example.com",
    "password": "caulong1",  # AC-01: exactly 8 characters
    "display_name": "Lan Anh",
    "phone": "0912 345 678",
    "skill_level": 3,
}


def field_codes(**overrides: object) -> dict[str, str]:
    with pytest.raises(InvalidInput) as error:
        validate_registration(**{**VALID, **overrides})
    return {f.field: f.code for f in error.value.fields}


def test_valid_registration_is_trimmed_and_normalised() -> None:
    registration = validate_registration(
        **{
            **VALID,
            "email": "  Lan.Anh@Example.COM ",
            "display_name": "  Lan Anh ",
            "phone": " 0912 ",
        }
    )
    assert registration.email == "lan.anh@example.com"
    assert registration.display_name == "Lan Anh"
    assert registration.phone == "0912"
    assert registration.password == "caulong1"
    assert registration.skill_level is SkillLevel.AVERAGE


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"email": "lan.anh@"}, {"email": "invalid_format"}),  # AC-02b
        ({"email": "no-at-sign.example.com"}, {"email": "invalid_format"}),
        ({"email": "a b@example.com"}, {"email": "invalid_format"}),
        ({"email": "   "}, {"email": "required"}),
        ({"email": None}, {"email": "required"}),
        ({"email": "x" * 250 + "@a.vn"}, {"email": "invalid_format"}),
        ({"password": "cau1234"}, {"password": "too_short"}),  # AC-02c: 7 characters
        ({"password": "caulongvui"}, {"password": "letters_and_digits_required"}),  # AC-02d
        ({"password": "12345678"}, {"password": "letters_and_digits_required"}),
        # The valid password with its digit replaced by ARABIC-INDIC DIGIT THREE (not 0-9).
        (
            {"password": VALID["password"].replace("1", chr(0x0663))},
            {"password": "letters_and_digits_required"},
        ),
        ({"password": ""}, {"password": "required"}),
        ({"password": "a1" * 37}, {"password": "too_long"}),  # 74 bytes > bcrypt limit 72
        ({"display_name": ""}, {"display_name": "required"}),  # AC-02e
        ({"display_name": "   "}, {"display_name": "required"}),
        ({"display_name": "n" * 51}, {"display_name": "too_long"}),  # AC-02e: 51 characters
        ({"skill_level": None}, {"skill_level": "required"}),  # AC-02f
        ({"skill_level": 0}, {"skill_level": "out_of_range"}),
        ({"skill_level": 6}, {"skill_level": "out_of_range"}),
        ({"skill_level": True}, {"skill_level": "out_of_range"}),
        ({"skill_level": "3"}, {"skill_level": "out_of_range"}),
        ({"phone": ""}, {"phone": "required"}),  # AC-02g
        ({"phone": "   "}, {"phone": "required"}),
        ({"phone": "0" * 21}, {"phone": "too_long"}),
    ],
)
def test_each_invalid_field_is_reported_on_that_field(
    overrides: dict[str, object], expected: dict[str, str]
) -> None:
    assert field_codes(**overrides) == expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"display_name": "n" * 50},  # upper boundary of 1-50
        {"display_name": "N"},
        {"password": "a1" * 36},  # exactly 72 bytes
        {"password": "Cầu lông 2026"},  # non-ASCII letters are fine next to ASCII ones
        {"phone": "0" * 20},
        {"skill_level": 1},
        {"skill_level": 5},
    ],
)
def test_boundary_values_are_accepted(overrides: dict[str, object]) -> None:
    validate_registration(**{**VALID, **overrides})


def test_every_invalid_field_is_reported_at_once() -> None:
    codes = field_codes(email="x", password="short", display_name="", phone="", skill_level=None)
    assert set(codes) == {"email", "password", "display_name", "phone", "skill_level"}


def test_passwords_are_not_trimmed() -> None:
    assert validate_registration(**{**VALID, "password": " caulong1 "}).password == " caulong1 "


# --- FR-06 profile changes ----------------------------------------------------------------


def test_only_sent_fields_are_changed() -> None:
    assert validate_profile_changes({"phone": " 0909 "}).phone == "0909"
    assert validate_profile_changes({"phone": " 0909 "}).skill_level is None
    assert validate_profile_changes({"skill_level": 5}).skill_level is SkillLevel.GOOD
    assert validate_profile_changes({}).is_empty


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"phone": ""}, {"phone": "required"}),  # AC-52
        ({"phone": None}, {"phone": "required"}),
        ({"skill_level": None}, {"skill_level": "required"}),
        ({"skill_level": 9}, {"skill_level": "out_of_range"}),
        ({"phone": "", "skill_level": 3}, {"phone": "required"}),
    ],
)
def test_invalid_profile_changes_are_rejected(
    changes: dict[str, object], expected: dict[str, str]
) -> None:
    with pytest.raises(InvalidInput) as error:
        validate_profile_changes(changes)
    assert {f.field: f.code for f in error.value.fields} == expected
