"""UC-16 reads are scoped to the signed-in player, with server-time hold warnings."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import NotFound
from app.domain.notification import HoldWarning, Notification
from app.domain.policy_parameters import PolicyParameters


class NotificationRepository(Protocol):
    def list_for(self, recipient: UUID) -> list[Notification]: ...

    def mark_read(
        self,
        recipient: UUID,
        notification_id: int,
        now: datetime,
    ) -> Notification | None: ...

    def holds_expiring_between(
        self,
        host: UUID,
        now: datetime,
        until: datetime,
    ) -> list[HoldWarning]: ...


class NotificationService:
    def __init__(
        self,
        store: NotificationRepository,
        access: AccessPolicy,
        clock: Clock,
        policy: PolicyParameters,
    ) -> None:
        self._store = store
        self._access = access
        self._clock = clock
        self._policy = policy

    def list_own(self, actor: Actor) -> list[Notification]:
        self._access.require_role(actor, Role.PLAYER)
        return self._store.list_for(actor.account_id)

    def open(self, actor: Actor, notification_id: int) -> Notification:
        self._access.require_role(actor, Role.PLAYER)
        item = self._store.mark_read(actor.account_id, notification_id, self._clock.now())
        if item is None:
            raise NotFound("Notification not found.")
        return item

    def hold_warnings(self, actor: Actor) -> tuple[list[HoldWarning], datetime]:
        self._access.require_role(actor, Role.PLAYER)
        now = self._clock.now()
        return self._store.holds_expiring_between(
            actor.account_id, now, now + self._policy.hold_expiry_warning
        ), now
