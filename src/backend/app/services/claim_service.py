"""ClaimService: the Court Claims component shared by every operation that claims a court
interval (PA3 Section 3.4, Figure 4.4c; UC-14; BR-03, BR-04, ADR-003, ADR-004).

Callers (F03 soft lock, F05 external booking, F06 recruitment hold) follow this order inside the
request's transaction:

    uow.lock_venue("share")            # first lock of the transaction (Venue -> Account -> ...)
    uow.lock_account(...)              # only if the caller counts something per account (L)
    interval = claims.check_interval(court_id, start, end, now)     # UC-14 bounds, 422
    ...caller-specific rules: hold window, lock duration, headcount...
    claim_id = claims.place(NewClaim(...), now)      # rechecks the bounds; 409 if taken

The venue share lock keeps the operating hours and the court status unchanged until the claim
commits, so a configuration change (F05, lock_venue("update")) and a new claim never both commit
on stale data (FR-26, BR-14). Overlap is not checked here: the exclusion constraint
ex_court_claims_no_overlap is the final guard, also under concurrent requests (NFR-08).
"""

from datetime import datetime

from app.core.clock import require_aware
from app.domain.claims import INTERVAL_PROBLEM_FIELD, NewClaim
from app.domain.errors import FieldError, IntervalTaken, InvalidInput, NotFound
from app.domain.interval import CourtInterval, IntervalPolicy, IntervalProblem
from app.domain.policy_parameters import PolicyParameters
from app.services.ports import (
    ClaimOverlap,
    ClaimStore,
    CourtRepository,
    UnitOfWork,
    VenueRepository,
)

_VENUE_LOCK_REQUIRED = "lock_venue('share') must be the first lock before a claim is written"

# Short English explanations for API clients; the web client maps the codes to Vietnamese.
_MESSAGES: dict[IntervalProblem, str] = {
    IntervalProblem.NOT_WHOLE_SLOTS: "The interval must consist of whole slots.",
    IntervalProblem.OUTSIDE_OPERATING_HOURS: "The interval must be within operating hours.",
    IntervalProblem.IN_PAST: "The interval must start later than the current time.",
    IntervalProblem.COURT_SUSPENDED: "The court is suspended and accepts no new claim.",
}


class ClaimService:
    def __init__(
        self,
        venues: VenueRepository,
        courts: CourtRepository,
        claims: ClaimStore,
        uow: UnitOfWork,
        parameters: PolicyParameters,
    ) -> None:
        self._venues = venues
        self._courts = courts
        self._claims = claims
        self._uow = uow
        self._intervals = IntervalPolicy(parameters.slot_length)

    def _require_venue_lock(self) -> None:
        # A programming error, not a client error: the configuration could change meanwhile.
        if not self._uow.venue_locked:
            raise RuntimeError(_VENUE_LOCK_REQUIRED)

    def check_interval(
        self, court_id: int, start: datetime, end: datetime, now: datetime
    ) -> CourtInterval:
        """UC-14 main flow, step 2 for a new claim: the interval must be whole slots within the
        operating hours of one day, start later than server time and be on an Active court
        (BR-03, BR-14). Each problem is reported on its request field (InvalidInput, HTTP 422).
        """
        self._require_venue_lock()
        # The API parses start and end as aware datetimes; a naive one is a programming error.
        require_aware(start)
        require_aware(end)
        venue = self._venues.get_venue()
        if venue is None:
            raise NotFound("The venue is not configured.")
        court = self._courts.get_court(court_id)
        if court is None:
            raise InvalidInput([FieldError("court_id", "not_found", "Court not found.")])
        if end <= start:
            raise InvalidInput(
                [FieldError("end", "not_after_start", "The end must be later than the start.")]
            )
        interval = CourtInterval(court_id=court_id, start=start, end=end)
        problem = self._intervals.check_bounds(interval, court, venue, now)
        if problem is not None:
            raise InvalidInput(
                [FieldError(INTERVAL_PROBLEM_FIELD[problem], problem.value, _MESSAGES[problem])]
            )
        return interval

    def place(self, claim: NewClaim, now: datetime) -> int:
        """Write a hold or soft lock after the caller's own rules (hold window, lock duration).

        The interval is checked again (check_interval), so no caller can write a claim on a
        suspended court or a past slot, even if it skipped the check. Calling check_interval
        first is still useful: it reports interval problems before the caller's own rules.

        Holds and soft locks that expired by server time but are still stored as ACTIVE are
        then marked EXPIRED on this interval, so the exclusion constraint never rejects an
        interval that the schedule shows as free (ADR-004, AC-08, AC-13). A remaining overlap
        is another party's valid right: IntervalTaken (HTTP 409), without saying whose.
        """
        start, end = claim.interval.start, claim.interval.end
        self.check_interval(claim.court_id, start, end, now)
        self._claims.expire_stale(claim.court_id, start, end, now)
        try:
            return self._claims.insert(claim)
        except ClaimOverlap:
            raise IntervalTaken() from None
