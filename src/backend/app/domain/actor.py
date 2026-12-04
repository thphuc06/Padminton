"""The authenticated principal of a request (PA3 Section 4.2.5, type Actor)."""

from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import Role


@dataclass(frozen=True)
class Actor:
    """account_id is the `sub` claim of a verified Supabase JWT; role comes from user_profiles.

    Neither a client-supplied role nor a customer name ever proves ownership (ADR-002).
    """

    account_id: UUID
    role: Role

    @property
    def is_admin(self) -> bool:
        return self.role is Role.ADMIN
