"""SupabaseIdentityProvider: request shape and error mapping, with HTTP replaced by a fake.

The response bodies are the ones the local Supabase Auth (v2.198) returned for each case.
"""

from collections.abc import Callable
from uuid import uuid4

import httpx
import pytest

from app.adapters.auth_admin import SupabaseIdentityProvider
from app.domain.account import Registration
from app.domain.enums import SkillLevel
from app.services.ports import (
    EmailAlreadyRegistered,
    EmailRejected,
    IdentityProviderError,
    PasswordRejected,
)

REGISTRATION = Registration(
    email="lan.anh@example.com",
    password="caulong1",
    display_name="Lan Anh",
    phone="0901000001",
    skill_level=SkillLevel.AVERAGE,
)


@pytest.fixture
def provider(make_settings) -> SupabaseIdentityProvider:
    return SupabaseIdentityProvider(
        make_settings(
            supabase_url="http://auth.test/", supabase_service_role_key="sb_secret_test_key"
        )
    )


def fake_post(
    monkeypatch: pytest.MonkeyPatch, responder: Callable[..., httpx.Response]
) -> list[dict]:
    calls: list[dict] = []

    def post(url: str, **kwargs: object) -> httpx.Response:
        calls.append({"url": url, **kwargs})
        return responder()

    monkeypatch.setattr(httpx, "post", post)
    return calls


def test_creates_a_confirmed_identity_with_the_trigger_metadata(
    provider: SupabaseIdentityProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    new_id = uuid4()
    calls = fake_post(monkeypatch, lambda: httpx.Response(200, json={"id": str(new_id)}))

    assert provider.create_identity(REGISTRATION) == new_id

    call = calls[0]
    assert call["url"] == "http://auth.test/auth/v1/admin/users"
    assert call["headers"] == {"apikey": "sb_secret_test_key"}  # new keys: no Bearer header
    assert call["json"]["email_confirm"] is True
    # The three keys read by the on_auth_user_created trigger; no role is ever sent.
    assert call["json"]["user_metadata"] == {
        "display_name": "Lan Anh",
        "phone": "0901000001",
        "skill_level": 3,
    }


def test_legacy_jwt_service_key_is_also_sent_as_bearer(
    make_settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = SupabaseIdentityProvider(
        make_settings(supabase_url="http://auth.test", supabase_service_role_key="eyJlegacy")
    )
    calls = fake_post(monkeypatch, lambda: httpx.Response(201, json={"id": str(uuid4())}))
    provider.create_identity(REGISTRATION)
    assert calls[0]["headers"] == {"apikey": "eyJlegacy", "Authorization": "Bearer eyJlegacy"}


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (
            422,
            {"error_code": "email_exists", "msg": "A user with this email ..."},
            EmailAlreadyRegistered,
        ),
        (
            422,
            {"error_code": "weak_password", "msg": "Password should contain ..."},
            PasswordRejected,
        ),
        (
            400,
            {
                "error_code": "validation_failed",
                "msg": "Unable to validate email address: invalid format",
            },
            EmailRejected,
        ),
        (400, {"error_code": "validation_failed", "msg": "Something else"}, IdentityProviderError),
        (500, {"code": "23514", "message": "violates check constraint"}, IdentityProviderError),
        (502, None, IdentityProviderError),
    ],
)
def test_error_responses_are_mapped(
    provider: SupabaseIdentityProvider,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    body: dict | None,
    expected: type[Exception],
) -> None:
    response = (
        httpx.Response(status, json=body)
        if body is not None
        else httpx.Response(status, text="<html>")
    )
    fake_post(monkeypatch, lambda: response)
    with pytest.raises(expected):
        provider.create_identity(REGISTRATION)


def test_network_failure_is_a_provider_error(
    provider: SupabaseIdentityProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreachable() -> httpx.Response:
        raise httpx.ConnectError("unreachable")

    fake_post(monkeypatch, unreachable)
    with pytest.raises(IdentityProviderError):
        provider.create_identity(REGISTRATION)


def test_missing_configuration_is_a_provider_error(make_settings) -> None:
    with pytest.raises(IdentityProviderError):
        SupabaseIdentityProvider(make_settings()).create_identity(REGISTRATION)
