from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from app.adapters.token_adapter import InvalidTokenError, TokenAdapter
from tests.conftest import TEST_JWT_SECRET


def _token(secret: str = TEST_JWT_SECRET, **claims: object) -> str:
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "exp": now + timedelta(hours=1),
    }
    payload.update(claims)
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest.fixture
def adapter(make_settings) -> TokenAdapter:
    return TokenAdapter(make_settings())


def test_valid_token_returns_the_account_id(adapter: TokenAdapter) -> None:
    account_id = uuid4()
    assert adapter.verify(_token(sub=str(account_id))) == account_id


def test_role_inside_the_token_is_ignored(adapter: TokenAdapter) -> None:
    # TC-10: only the account id is taken from the token; the role comes from user_profiles.
    account_id = uuid4()
    token = _token(sub=str(account_id), user_metadata={"role": "admin"}, role="admin")
    assert adapter.verify(token) == account_id


@pytest.mark.parametrize(
    "token",
    [
        _token(exp=datetime.now(UTC) - timedelta(seconds=60)),
        _token(secret="forged-secret-forged-secret-forged-secret"),
        _token(aud="anon"),
        _token(sub="not-a-uuid"),
        _token(iat=datetime.now(UTC) + timedelta(seconds=60)),
        "not-a-jwt",
        jwt.encode({"sub": str(uuid4()), "aud": "authenticated"}, key=None, algorithm="none"),
    ],
    ids=[
        "expired",
        "forged",
        "wrong-audience",
        "bad-sub",
        "issued-in-future",
        "garbage",
        "alg-none",
    ],
)
def test_invalid_tokens_are_rejected(adapter: TokenAdapter, token: str) -> None:
    with pytest.raises(InvalidTokenError):
        adapter.verify(token)


def test_small_clock_skew_is_tolerated(adapter: TokenAdapter) -> None:
    # A server a few seconds behind Supabase Auth sees iat slightly in the future.
    account_id = uuid4()
    token = _token(sub=str(account_id), iat=datetime.now(UTC) + timedelta(seconds=5))
    assert adapter.verify(token) == account_id
