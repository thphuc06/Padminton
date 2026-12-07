"""AccessPolicy: role and ownership checks on the server (PA3 Section 4.2.3; FR-05, BR-01, NFR-11).

Every protected service operation calls these checks before it reads private data or changes
anything.
"""

from uuid import UUID

from app.domain.actor import Actor
from app.domain.booking import BookingSource
from app.domain.enums import Role
from app.domain.errors import Forbidden


class AccessPolicy:
    def require_role(self, actor: Actor, role: Role) -> None:
        """Reject (403) unless the actor has exactly this role."""
        if actor.role is not role:
            raise Forbidden(f"This operation requires the {role.value} role.")

    def require_owner(self, actor: Actor, owner_id: UUID) -> None:
        """Reject (403) unless the actor owns the resource (e.g. the host of a post)."""
        if actor.account_id != owner_id:
            raise Forbidden("Only the owner can perform this operation.")

    def authorize_cancellation(self, actor: Actor, source: BookingSource, owner_id: UUID) -> None:
        """BR-06: players cancel their own web bookings; admins cancel external bookings."""
        if source is BookingSource.WEB:
            self.require_role(actor, Role.PLAYER)
            self.require_owner(actor, owner_id)
        else:
            self.require_role(actor, Role.ADMIN)
