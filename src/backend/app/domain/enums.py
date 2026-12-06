"""Enumerations shared by the whole API (PA3 Section 4.2.2, Section 5.2.5).

The values are the ones stored in the database CHECK constraints, so they can be written to
and read from SQL without any mapping.
"""

from enum import IntEnum, StrEnum


class Role(StrEnum):
    """Application role, stored in user_profiles.role (BR-01). Host is not a role."""

    PLAYER = "player"
    ADMIN = "admin"


class CourtStatus(StrEnum):
    """courts.status (FR-22, FR-25): a suspended court accepts no new occupancy right."""

    ACTIVE = "active"
    SUSPENDED = "suspended"


class ClaimKind(StrEnum):
    """court_claims.kind (BR-04): the three kinds of occupancy right."""

    BOOKING = "booking"
    TEMPORARY_HOLD = "temporary_hold"  # recruitment-post hold (F06)
    SOFT_LOCK = "soft_lock"  # direct or external booking in progress (F03, F05)


class ClaimStatus(StrEnum):
    """court_claims.status (PA3 Section 5.2.5). Only an active claim can block an interval."""

    ACTIVE = "active"
    EXPIRED = "expired"
    RELEASED = "released"
    CANCELED = "canceled"


class JoinRequestStatus(StrEnum):
    """join_requests.status (SRS Table 5.3b): Pending until decided or invalidated."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    INVALID = "invalid"


class SkillLevel(IntEnum):
    """Self-reported skill scale of BR-13, lowest to highest (user_profiles.skill_level)."""

    WEAK = 1
    BELOW_AVERAGE = 2
    AVERAGE = 3
    ABOVE_AVERAGE = 4
    GOOD = 5
