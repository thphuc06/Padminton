"""SupabaseIdentityProvider: creates identities through the Supabase Auth Admin API.

Registration goes through the API (ADR-002): public sign-up is disabled in Supabase Auth, so
only this server-side call, made with the service-role key, can create an identity. The
trigger on auth.users creates the player profile from the three metadata keys display_name,
phone and skill_level (supabase/migrations, PR #160 choice 5) in the same transaction.

Error responses observed on the local stack (Supabase Auth v2.198):
- 422 error_code=email_exists        -> EmailAlreadyRegistered
- 422 error_code=weak_password       -> PasswordRejected
- 400 error_code=validation_failed   "Unable to validate email address" -> EmailRejected
- 500 (e.g. a profile CHECK failed in the trigger; nothing is created)  -> IdentityProviderError
The password and the service key are never logged.
"""

from uuid import UUID

import httpx

from app.core.config import Settings
from app.domain.account import Registration
from app.services.ports import (
    EmailAlreadyRegistered,
    EmailRejected,
    IdentityProviderError,
    PasswordRejected,
)

TIMEOUT_SECONDS = 15.0


class SupabaseIdentityProvider:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.supabase_url.rstrip("/")
        self._service_key = settings.supabase_service_role_key.get_secret_value()

    def _headers(self) -> dict[str, str]:
        headers = {"apikey": self._service_key}
        if self._service_key.startswith("eyJ"):  # legacy JWT service_role key
            headers["Authorization"] = f"Bearer {self._service_key}"
        return headers

    def create_identity(self, registration: Registration) -> UUID:
        if not self._base_url or not self._service_key:
            raise IdentityProviderError("Supabase Auth is not configured")
        body = {
            "email": registration.email,
            "password": registration.password,
            "email_confirm": True,  # e-mail confirmation is off (CON-04)
            "user_metadata": {
                "display_name": registration.display_name,
                "phone": registration.phone,
                "skill_level": int(registration.skill_level),
            },
        }
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/admin/users",
                headers=self._headers(),
                json=body,
                timeout=TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            raise IdentityProviderError(type(exc).__name__) from None

        if response.status_code in (200, 201):
            return UUID(response.json()["id"])

        error_code, message = _error_details(response)
        if error_code in ("email_exists", "user_already_exists"):
            raise EmailAlreadyRegistered(error_code)
        if error_code == "weak_password":
            raise PasswordRejected(error_code)
        if error_code in ("email_address_invalid", "validation_failed") and "email" in message:
            raise EmailRejected(error_code)
        raise IdentityProviderError(f"HTTP {response.status_code} {error_code}")


def _error_details(response: httpx.Response) -> tuple[str, str]:
    try:
        payload = response.json()
    except ValueError:
        return "", ""
    if not isinstance(payload, dict):
        return "", ""
    code = payload.get("error_code") or payload.get("code") or ""
    message = payload.get("msg") or payload.get("message") or ""
    return str(code), str(message).lower()
