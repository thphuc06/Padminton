"""Typed business errors (PA3 Section 4.2.5, "Result and error types").

Services raise these; the API layer maps each one to one HTTP status and one JSON shape
(app/api/errors.py). Add new error types here when a feature needs them (for example Expired,
PriceChanged or HoldLimitReached) instead of raising HTTPException from a service.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.pricing import Quote


@dataclass(frozen=True)
class FieldError:
    """One problem with one input field.

    `code` is stable and machine-readable (the web client maps it to Vietnamese text);
    `message` is a short English explanation for developers and API clients.
    """

    field: str
    code: str
    message: str


class DomainError(Exception):
    """Base class of every business error. `code` is the stable error code in the response."""

    code = "error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Unauthorized(DomainError):
    """No valid authentication (HTTP 401, NFR-11)."""

    code = "unauthorized"


class Forbidden(DomainError):
    """Authenticated, but the role or ownership does not allow the operation (HTTP 403, NFR-11)."""

    code = "forbidden"


class NotFound(DomainError):
    code = "not_found"


class Conflict(DomainError):
    """The operation conflicts with the current state, e.g. an occupied interval (HTTP 409)."""

    code = "conflict"


class LockExpired(Conflict):
    code = "lock_expired"


class PriceChanged(Conflict):
    code = "price_changed"

    def __init__(self, quote: Quote) -> None:
        super().__init__("The price changed. Accept the new total to confirm.")
        self.quote = quote


class SaveFailed(DomainError):
    """The change could not be saved; nothing was changed (HTTP 500, e.g. UC-01 E2)."""

    code = "save_failed"


class InvalidInput(DomainError):
    """One or more input fields are invalid (HTTP 422). Every field error is reported at once."""

    code = "invalid_input"

    def __init__(
        self, fields: Iterable[FieldError], message: str = "The submitted data is invalid."
    ) -> None:
        super().__init__(message)
        self.fields: tuple[FieldError, ...] = tuple(fields)
