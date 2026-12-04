"""AccessPolicy: role and ownership checks on the server (PA3 Section 4.2.3; FR-05, BR-01, NFR-11).

Every protected service operation calls these checks before it reads private data or changes
anything. authorizeCancellation (BR-06) is added with F04.
"""

from uuid import UUID

from app.domain.actor import Actor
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
