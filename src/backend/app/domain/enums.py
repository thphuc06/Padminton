"""Enumerations shared by the whole API (PA3 Section 4.2.2, Section 5.2.5).

The values are the ones stored in the database CHECK constraints, so they can be written to
and read from SQL without any mapping.
"""

from enum import IntEnum, StrEnum


class Role(StrEnum):
    """Application role, stored in user_profiles.role (BR-01). Host is not a role."""

    PLAYER = "player"
    ADMIN = "admin"


class SkillLevel(IntEnum):
    """Self-reported skill scale of BR-13, lowest to highest (user_profiles.skill_level)."""

    WEAK = 1
    BELOW_AVERAGE = 2
    AVERAGE = 3
    ABOVE_AVERAGE = 4
    GOOD = 5
