"""ProfileService: a player's own profile (PA3 Section 4.2.4; UC-13; FR-06, BR-16).

There is no account id in the requests: the profile is always the actor's own, so one player
can never read or change another player's profile (NFR-11, NFR-15). A new skill level applies
only to join requests submitted afterwards, because each request stores its own snapshot
(FR-06, BR-13); nothing here touches existing requests.
"""

from collections.abc import Mapping

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.account import AccountProfile, validate_profile_changes
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import Unauthorized
from app.services.ports import AccountRepository


class ProfileService:
    def __init__(self, accounts: AccountRepository, access: AccessPolicy, clock: Clock) -> None:
        self._accounts = accounts
        self._access = access
        self._clock = clock

    def get_own_profile(self, actor: Actor) -> AccountProfile:
        profile = self._accounts.get_profile(actor.account_id)
        if profile is None:
            raise Unauthorized("This account has no profile.")
        return profile

    def update_own_profile(self, actor: Actor, changes: Mapping[str, object]) -> AccountProfile:
        """UC-13: validate, then save the phone and/or skill level together (atomic).

        Only players have a contact phone and a skill level (FR-06, UC-13 primary actor), so
        administrators are rejected with 403. On any error nothing is saved (UC-13 E1).
        """
        self._access.require_role(actor, Role.PLAYER)
        validated = validate_profile_changes(changes)
        if not validated.is_empty:  # UC-13 A1: nothing changed, nothing saved
            self._accounts.update_profile(
                actor.account_id,
                phone=validated.phone,
                skill_level=validated.skill_level,
                updated_at=self._clock.now(),
            )
        return self.get_own_profile(actor)
