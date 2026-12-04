"""AuthService: registration and the Actor of a request (PA3 Section 4.2.4; UC-01, UC-02).

Log in and log out run between the web client and Supabase Auth; the API never sees a
password except once, at registration (ADR-002). PA3 names the request check
AuthService.authenticate(token); here it is split in two steps: the API layer verifies the
JWT with TokenAdapter (401 without touching the database), then load_actor reads the role
from user_profiles, never from the token.
"""

from uuid import UUID

from app.domain.account import AccountProfile, validate_registration
from app.domain.actor import Actor
from app.domain.errors import FieldError, InvalidInput, SaveFailed, Unauthorized
from app.services.ports import (
    AccountRepository,
    EmailAlreadyRegistered,
    EmailRejected,
    IdentityProvider,
    IdentityProviderError,
    PasswordRejected,
)


class AuthService:
    def __init__(self, identity: IdentityProvider, accounts: AccountRepository) -> None:
        self._identity = identity
        self._accounts = accounts

    def register(
        self,
        *,
        email: object,
        password: object,
        display_name: object,
        phone: object,
        skill_level: object,
    ) -> AccountProfile:
        """UC-01: validate (FR-01, FR-02), create the identity, return the new player profile.

        The trigger on auth.users creates the profile in the same transaction as the identity
        and always sets role = player, so public registration never creates an administrator.
        """
        registration = validate_registration(
            email=email,
            password=password,
            display_name=display_name,
            phone=phone,
            skill_level=skill_level,
        )
        try:
            account_id = self._identity.create_identity(registration)
        except EmailAlreadyRegistered:
            raise InvalidInput(
                [FieldError("email", "email_taken", "This email is already in use.")]
            ) from None
        except EmailRejected:
            raise InvalidInput(
                [FieldError("email", "invalid_format", "Enter a valid email address.")]
            ) from None
        except PasswordRejected:
            raise InvalidInput(
                [
                    FieldError(
                        "password",
                        "letters_and_digits_required",
                        "Password must have at least 8 characters with letters and digits.",
                    )
                ]
            ) from None
        except IdentityProviderError:
            raise SaveFailed("The account could not be created. Please try again.") from None

        profile = self._accounts.get_profile(account_id)
        if profile is None:  # the trigger did not run: never report success (UC-01 E2)
            raise SaveFailed("The account could not be created. Please try again.")
        return profile

    def load_actor(self, account_id: UUID) -> Actor:
        """Return the Actor of a verified token; the role comes from user_profiles (FR-03)."""
        role = self._accounts.get_role(account_id)
        if role is None:
            raise Unauthorized("This account has no profile.")
        return Actor(account_id=account_id, role=role)
