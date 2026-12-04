"""ProfileService with in-memory fakes (UC-13, FR-06; AC-51, AC-52; NFR-11)."""

from datetime import timedelta
from uuid import uuid4

import pytest

from app.core.clock import FrozenClock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role, SkillLevel
from app.domain.errors import Forbidden, InvalidInput, Unauthorized
from app.services.profile_service import ProfileService
from tests.unit.fakes import FakeAccounts, player


@pytest.fixture
def accounts() -> FakeAccounts:
    return FakeAccounts()


@pytest.fixture
def service(accounts: FakeAccounts, frozen_clock: FrozenClock) -> ProfileService:
    return ProfileService(accounts, AccessPolicy(), frozen_clock)


def actor_for(profile_role: Role, accounts: FakeAccounts, clock: FrozenClock) -> Actor:
    profile = accounts.add(player(clock.now(), role=profile_role))
    return Actor(profile.account_id, profile_role)


def test_player_reads_own_profile(
    service: ProfileService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    actor = actor_for(Role.PLAYER, accounts, frozen_clock)
    assert service.get_own_profile(actor).account_id == actor.account_id


def test_profile_of_unknown_account_is_unauthorized(service: ProfileService) -> None:
    with pytest.raises(Unauthorized):
        service.get_own_profile(Actor(uuid4(), Role.PLAYER))


def test_player_updates_phone_and_skill_with_the_server_time(
    service: ProfileService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    # AC-51
    actor = actor_for(Role.PLAYER, accounts, frozen_clock)
    frozen_clock.advance(timedelta(minutes=5))

    profile = service.update_own_profile(actor, {"phone": " 0988 777 666 ", "skill_level": 1})

    assert profile.phone == "0988 777 666"
    assert profile.skill_level is SkillLevel.WEAK
    assert accounts.updates[-1]["at"] == frozen_clock.now()


def test_empty_phone_is_rejected_and_nothing_is_saved(
    service: ProfileService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    # AC-52: the previous values stay unchanged, including a valid skill sent together.
    actor = actor_for(Role.PLAYER, accounts, frozen_clock)
    with pytest.raises(InvalidInput):
        service.update_own_profile(actor, {"phone": "", "skill_level": 5})
    assert accounts.updates == []
    assert accounts.profiles[actor.account_id].skill_level is SkillLevel.AVERAGE


def test_no_changes_saves_nothing(
    service: ProfileService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    # UC-13 A1
    actor = actor_for(Role.PLAYER, accounts, frozen_clock)
    assert service.update_own_profile(actor, {}).phone == "0901000001"
    assert accounts.updates == []


def test_administrator_cannot_use_the_player_profile_update(
    service: ProfileService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    actor = actor_for(Role.ADMIN, accounts, frozen_clock)
    with pytest.raises(Forbidden):
        service.update_own_profile(actor, {"phone": "0900000000"})
    assert accounts.updates == []
