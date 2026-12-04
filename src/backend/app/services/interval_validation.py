"""Read-only UC-14 validation inside the calling operation's transaction."""

from datetime import datetime

from app.domain.errors import Conflict, FieldError, InvalidInput
from app.domain.interval import CourtInterval, IntervalPolicy
from app.domain.venue import Court, VenueConfig
from app.services.ports import ClaimAvailability


class IntervalValidator:
    def __init__(self, policy: IntervalPolicy, claims: ClaimAvailability) -> None:
        self._policy = policy
        self._claims = claims

    def require_available(
        self,
        interval: CourtInterval,
        court: Court,
        venue: VenueConfig,
        now: datetime,
        *,
        validated_claim_id: int | None = None,
    ) -> None:
        """A caller may exclude its exact, already authorized claim during conversion."""
        problem = self._policy.check_bounds(interval, court, venue, now)
        if problem is not None:
            raise InvalidInput(
                [FieldError("interval", problem.value, "The interval is invalid for this court.")]
            )
        if self._claims.has_overlap(interval, now, excluding=validated_claim_id):
            raise Conflict("The selected interval is already held or booked.")
