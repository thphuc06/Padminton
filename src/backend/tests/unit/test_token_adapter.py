from collections.abc import Callable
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


# Each token is built when its test runs, not when pytest collects the tests: a time taken at
# collection can be stale by the time a long suite reaches the test (an iat 60 s in the future
# is no longer beyond the 10 s clock skew once the suite has run for 50 s).
INVALID_TOKENS: dict[str, Callable[[], str]] = {
    "expired": lambda: _token(exp=datetime.now(UTC) - timedelta(seconds=60)),
    "forged": lambda: _token(secret="forged-secret-forged-secret-forged-secret"),
    "wrong-audience": lambda: _token(aud="anon"),
    "bad-sub": lambda: _token(sub="not-a-uuid"),
    "issued-in-future": lambda: _token(iat=datetime.now(UTC) + timedelta(seconds=60)),
    "garbage": lambda: "not-a-jwt",
    "alg-none": lambda: jwt.encode(
        {"sub": str(uuid4()), "aud": "authenticated"}, key=None, algorithm="none"
    ),
}


@pytest.mark.parametrize("make_token", list(INVALID_TOKENS.values()), ids=list(INVALID_TOKENS))
def test_invalid_tokens_are_rejected(adapter: TokenAdapter, make_token: Callable[[], str]) -> None:
    with pytest.raises(InvalidTokenError):
        adapter.verify(make_token())


def test_small_clock_skew_is_tolerated(adapter: TokenAdapter) -> None:
    # A server a few seconds behind Supabase Auth sees iat slightly in the future.
    account_id = uuid4()
    token = _token(sub=str(account_id), iat=datetime.now(UTC) + timedelta(seconds=5))
    assert adapter.verify(token) == account_id
