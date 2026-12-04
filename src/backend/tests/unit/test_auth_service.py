"""AuthService with in-memory fakes (UC-01, FR-01-FR-03; AC-01, AC-02a)."""

from uuid import uuid4

import pytest

from app.core.clock import FrozenClock
from app.domain.enums import Role, SkillLevel
from app.domain.errors import InvalidInput, SaveFailed, Unauthorized
from app.services.auth_service import AuthService
from app.services.ports import EmailRejected, IdentityProviderError, PasswordRejected
from tests.unit.fakes import FakeAccounts, FakeIdentityProvider, player

FORM = {
    "email": "Lan.Anh@Example.com",
    "password": "caulong1",
    "display_name": "Lan Anh",
    "phone": "0901000001",
    "skill_level": 3,
}


@pytest.fixture
def accounts() -> FakeAccounts:
    return FakeAccounts()


@pytest.fixture
def identity(accounts: FakeAccounts, frozen_clock: FrozenClock) -> FakeIdentityProvider:
    return FakeIdentityProvider(accounts, frozen_clock.now())


@pytest.fixture
def service(identity: FakeIdentityProvider, accounts: FakeAccounts) -> AuthService:
    return AuthService(identity, accounts)


def test_registration_creates_a_player_with_the_self_reported_skill(
    service: AuthService, identity: FakeIdentityProvider
) -> None:
    # AC-01
    profile = service.register(**FORM)
    assert profile.role is Role.PLAYER
    assert profile.skill_level is SkillLevel.AVERAGE
    assert profile.email == "lan.anh@example.com"
    assert profile.phone == "0901000001"
    assert identity.calls[0].email == "lan.anh@example.com"


def test_invalid_form_never_reaches_the_identity_provider(
    service: AuthService, identity: FakeIdentityProvider
) -> None:
    with pytest.raises(InvalidInput):
        service.register(**{**FORM, "password": "cau1234"})
    assert identity.calls == []


def test_an_email_in_use_is_reported_on_the_email_field(service: AuthService) -> None:
    # AC-02a
    service.register(**FORM)
    with pytest.raises(InvalidInput) as error:
        service.register(**FORM)
    assert [(f.field, f.code) for f in error.value.fields] == [("email", "email_taken")]


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (EmailRejected("validation_failed"), ("email", "invalid_format")),
        (PasswordRejected("weak_password"), ("password", "letters_and_digits_required")),
    ],
)
def test_provider_rejections_become_field_errors(
    service: AuthService,
    identity: FakeIdentityProvider,
    failure: Exception,
    expected: tuple[str, str],
) -> None:
    identity.fail_with = failure
    with pytest.raises(InvalidInput) as error:
        service.register(**FORM)
    assert [(f.field, f.code) for f in error.value.fields] == [expected]


def test_technical_failure_is_reported_as_save_failed(
    service: AuthService, identity: FakeIdentityProvider
) -> None:
    # UC-01 E2: the system reports failure and creates no account.
    identity.fail_with = IdentityProviderError("HTTP 500")
    with pytest.raises(SaveFailed):
        service.register(**FORM)


def test_missing_profile_after_creation_is_never_reported_as_success(
    service: AuthService, identity: FakeIdentityProvider
) -> None:
    identity.create_profile = False
    with pytest.raises(SaveFailed):
        service.register(**FORM)


def test_actor_role_comes_from_the_profile(
    service: AuthService, accounts: FakeAccounts, frozen_clock: FrozenClock
) -> None:
    admin = accounts.add(player(frozen_clock.now(), role=Role.ADMIN))
    actor = service.load_actor(admin.account_id)
    assert actor.account_id == admin.account_id
    assert actor.role is Role.ADMIN


def test_identity_without_profile_is_unauthorized(service: AuthService) -> None:
    with pytest.raises(Unauthorized):
        service.load_actor(uuid4())
