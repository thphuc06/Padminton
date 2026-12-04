"""TokenAdapter: verifies Supabase Auth JWTs (PA3 ADR-002, Section 4.2.5).

The API issues no tokens and stores no passwords. verify() checks the signature, expiry and
audience and returns the account id (the `sub` claim). The role is NOT read from the token;
it is loaded from the user_profiles row by the access-control layer.

Two signing modes are supported:
- HS256 with the project's JWT secret (local Supabase stack, legacy projects);
- asymmetric keys (RS256/ES256) published at <SUPABASE_URL>/auth/v1/.well-known/jwks.json.
"""

from datetime import timedelta
from uuid import UUID

import jwt

from app.core.config import Settings

AUDIENCE = "authenticated"
ASYMMETRIC_ALGORITHMS = ["RS256", "ES256"]
# Tolerated clock difference between Supabase Auth and this server when checking iat/exp.
# A machine a few seconds behind would otherwise reject a token issued "in the future".
CLOCK_SKEW = timedelta(seconds=10)


class InvalidTokenError(Exception):
    """The token is missing, malformed, expired, or not signed by Supabase Auth."""


class TokenAdapter:
    def __init__(self, settings: Settings) -> None:
        self._secret = settings.supabase_jwt_secret.get_secret_value()
        base_url = settings.supabase_url.rstrip("/")
        # The issuer is not compared: inside Docker the API reaches Supabase through another
        # host name than the one in the token. The signature already binds the token to the
        # project's keys.
        self._jwks = (
            jwt.PyJWKClient(f"{base_url}/auth/v1/.well-known/jwks.json", cache_keys=True)
            if base_url
            else None
        )

    def verify(self, token: str) -> UUID:
        try:
            algorithm = jwt.get_unverified_header(token).get("alg")
            if algorithm == "HS256":
                if not self._secret:
                    raise InvalidTokenError("HS256 tokens are not accepted")
                key: object = self._secret
                algorithms = ["HS256"]
            elif algorithm in ASYMMETRIC_ALGORITHMS and self._jwks is not None:
                key = self._jwks.get_signing_key_from_jwt(token).key
                algorithms = ASYMMETRIC_ALGORITHMS
            else:
                raise InvalidTokenError("unsupported signing algorithm")

            claims = jwt.decode(
                token,
                key=key,
                algorithms=algorithms,
                audience=AUDIENCE,
                leeway=CLOCK_SKEW,
                options={"require": ["exp", "sub"]},
            )
            return UUID(claims["sub"])
        except InvalidTokenError:
            raise
        except (jwt.PyJWTError, ValueError) as exc:
            raise InvalidTokenError(str(exc)) from exc
