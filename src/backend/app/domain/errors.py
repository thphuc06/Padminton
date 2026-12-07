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


class CancellationDeadlinePassed(Conflict):
    code = "cancellation_deadline_passed"


class HoldExpired(Conflict):
    """F09: the post's hold reached its deadline (or ended) before it was converted (BR-08,
    FR-49, AC-47). The post then shows Hold Expired; nothing is written."""

    code = "hold_expired"


class HoldConverted(Conflict):
    """F09: the post's hold is already a booking, so there is no hold left to quote."""

    code = "hold_converted"


class PriceChanged(Conflict):
    code = "price_changed"

    def __init__(self, quote: Quote) -> None:
        super().__init__("The price changed. Accept the new total to confirm.")
        self.quote = quote


class IntervalTaken(Conflict):
    """Another valid occupancy right covers part of the interval (BR-04, NFR-08; HTTP 409).

    Raised when ex_court_claims_no_overlap rejects a new claim. It never says who holds the
    interval (BR-16); the client reloads the schedule to show the current labels (FR-13).
    """

    code = "interval_taken"

    def __init__(self, message: str = "This time slot is no longer available.") -> None:
        super().__init__(message)


class HoldLimitReached(Conflict):
    """The host already has L valid recruitment holds (BR-09, FR-34; HTTP 409)."""

    code = "hold_limit_reached"


class PostNotEditable(Conflict):
    """The post is Closed, its hold expired or play has started (BR-22, UC-18 E1; HTTP 409)."""

    code = "post_not_editable"


class ImageTooLarge(DomainError):
    """An image is larger than 5,242,880 bytes (BR-17, NFR-03; HTTP 413)."""

    code = "image_too_large"


class UnsupportedImageType(DomainError):
    """An image is not a JPG or PNG file (BR-17, NFR-03; HTTP 415)."""

    code = "unsupported_image_type"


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
