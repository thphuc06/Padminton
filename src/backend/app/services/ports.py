"""Interfaces the services depend on (dependency inversion, PA3 Section 4.6).

Repositories and adapters implement them; unit tests replace them with in-memory fakes
(docs/test/test-conventions.md). Nothing here imports SQL, HTTP or Supabase code.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.account import AccountProfile, Registration
from app.domain.enums import Role, SkillLevel
from app.domain.schedule import CourtOccupancy
from app.domain.venue import Court, VenueConfig

# --- Identity provider (Supabase Auth Admin API) ------------------------------------------


class IdentityProviderError(Exception):
    """The identity could not be created for a technical reason (network, server error)."""


class EmailAlreadyRegistered(IdentityProviderError):
    """Another identity already uses this e-mail (AC-02a)."""


class EmailRejected(IdentityProviderError):
    """The identity provider rejected the e-mail address format."""


class PasswordRejected(IdentityProviderError):
    """The identity provider rejected the password under its password policy."""


class IdentityProvider(Protocol):
    def create_identity(self, registration: Registration) -> UUID:
        """Create a confirmed identity; the database trigger creates its player profile.

        Raises EmailAlreadyRegistered, EmailRejected, PasswordRejected or
        IdentityProviderError. The password is sent once and never stored or logged by the API.
        """
        ...


# --- Accounts ----------------------------------------------------------------------------


class AccountRepository(Protocol):
    def get_role(self, account_id: UUID) -> Role | None:
        """Role from user_profiles, or None when the identity has no profile."""
        ...

    def get_profile(self, account_id: UUID) -> AccountProfile | None: ...

    def update_profile(
        self,
        account_id: UUID,
        *,
        phone: str | None,
        skill_level: SkillLevel | None,
        updated_at: datetime,
    ) -> None:
        """Update the given values; None leaves a column unchanged."""
        ...


# --- Venue, courts and claims (F02) ----------------------------------------------------------


class VenueRepository(Protocol):
    def get_venue(self) -> VenueConfig | None:
        """The single venue row with its peak-price rules, or None if not configured."""
        ...


class CourtRepository(Protocol):
    def list_courts(self) -> list[Court]:
        """Every court, Active and Suspended, in a stable order."""
        ...

    def get_court(self, court_id: int) -> Court | None: ...


class ClaimRepository(Protocol):
    def list_occupancies(
        self, court_ids: Sequence[int], start: datetime, end: datetime
    ) -> list[CourtOccupancy]:
        """Active claims of these courts that overlap [start, end), without owner data."""
        ...
