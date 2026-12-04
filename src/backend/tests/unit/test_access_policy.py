"""AccessPolicy (FR-05, BR-01, NFR-11): role and ownership checks."""

from uuid import uuid4

import pytest

from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import Forbidden

policy = AccessPolicy()


def test_matching_role_passes_and_other_role_is_forbidden() -> None:
    admin = Actor(uuid4(), Role.ADMIN)
    player = Actor(uuid4(), Role.PLAYER)

    policy.require_role(admin, Role.ADMIN)
    policy.require_role(player, Role.PLAYER)
    with pytest.raises(Forbidden):
        policy.require_role(player, Role.ADMIN)
    with pytest.raises(Forbidden):
        policy.require_role(admin, Role.PLAYER)
    assert admin.is_admin and not player.is_admin


def test_only_the_owner_passes_the_ownership_check() -> None:
    owner = Actor(uuid4(), Role.PLAYER)
    policy.require_owner(owner, owner.account_id)
    with pytest.raises(Forbidden):
        policy.require_owner(Actor(uuid4(), Role.PLAYER), owner.account_id)
    # An administrator is not an owner either (BR-01: no override of other users' rights).
    with pytest.raises(Forbidden):
        policy.require_owner(Actor(uuid4(), Role.ADMIN), owner.account_id)
