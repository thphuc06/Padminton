"""Interfaces the services depend on (dependency inversion, PA3 Section 4.6).

Repositories and adapters implement them; unit tests replace them with in-memory fakes
(docs/test/test-conventions.md). Nothing here imports SQL, HTTP or Supabase code.
"""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.account import AccountProfile, Registration
from app.domain.enums import Role, SkillLevel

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
