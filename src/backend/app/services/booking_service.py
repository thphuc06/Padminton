"""F03: start, resume, release and confirm a direct booking (UC-05)."""

from datetime import datetime
from uuid import UUID

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.booking import MAX_HEADCOUNT, Booking, BookingQuote, LockOperation, SoftLock
from app.domain.enums import ClaimKind, ClaimStatus, Role
from app.domain.errors import (
    Conflict,
    FieldError,
    Forbidden,
    InvalidInput,
    LockExpired,
    NotFound,
    PriceChanged,
    SaveFailed,
)
from app.domain.interval import CourtInterval
from app.domain.policy_parameters import PolicyParameters
from app.domain.pricing import PricePolicy
from app.domain.venue import Court, VenueConfig
from app.services.interval_validation import IntervalValidator
from app.services.ports import (
    BookingRepository,
    ClaimAvailability,
    CourtRepository,
    VenueRepository,
    VenueShareLock,
)


class BookingService:
    def __init__(
        self,
        bookings: BookingRepository,
        claims: ClaimAvailability,
        courts: CourtRepository,
        venues: VenueRepository,
        validator: IntervalValidator,
        transaction: VenueShareLock,
        access: AccessPolicy,
        clock: Clock,
        parameters: PolicyParameters,
    ) -> None:
        self._bookings = bookings
        self._claims = claims
        self._courts = courts
        self._venues = venues
        self._validator = validator
        self._transaction = transaction
        self._access = access
        self._clock = clock
        self._parameters = parameters
        self._prices = PricePolicy(parameters.slot_length)

    def start_direct(
        self, actor: Actor, operation_id: UUID, interval: CourtInterval
    ) -> BookingQuote:
        self._access.require_role(actor, Role.PLAYER)
        self._transaction.lock_venue("share")
        existing = self._bookings.find_lock(operation_id)
        if existing is not None:
            return self._resume(actor, existing, interval)

        court, venue = self._configuration(interval)
        now = self._clock.now()
        try:
            self._validator.require_available(interval, court, venue, now)
        except Conflict:
            # The same operation may have completed after the first read.
            existing = self._bookings.find_lock(operation_id)
            if existing is not None:
                return self._resume(actor, existing, interval)
            raise

        self._claims.expire_stale_claims(interval, now)
        expires_at = min(now + self._parameters.soft_lock_duration, interval.start)
        lock_id = self._bookings.create_direct_lock(
            actor.account_id, operation_id, interval, now, expires_at
        )
        if lock_id is None:
            existing = self._bookings.find_lock(operation_id)
            if existing is not None:
                return self._resume(actor, existing, interval)
            raise Conflict("The selected interval is already held or booked.")
        return self._quote(lock_id, interval, court, venue, expires_at, now)

    def confirm_direct(
        self, actor: Actor, operation_id: UUID, lock_id: int, headcount: int, accepted_total: int
    ) -> Booking:
        self._access.require_role(actor, Role.PLAYER)
        self._transaction.lock_venue("share")
        lock = self._owned_lock(actor, operation_id, lock_id)
        now = self._clock.now()
        self._active_until(lock, now)
        court, venue = self._configuration(lock.interval)
        self._validator.require_available(
            lock.interval, court, venue, now, validated_claim_id=lock.id
        )
        if type(headcount) is not int or not 1 <= headcount <= MAX_HEADCOUNT:
            raise InvalidInput(
                [
                    FieldError(
                        "headcount", "invalid_headcount", "Enter a supported positive integer."
                    )
                ]
            )
        price = self._prices.quote(lock.interval, venue)
        if price.total != accepted_total:
            raise PriceChanged(price)
        return self._bookings.confirm(lock, headcount, price.total, now)

    def release_attempt(self, actor: Actor, operation_id: UUID, lock_id: int) -> None:
        self._access.require_role(actor, Role.PLAYER)
        lock = self._owned_lock(actor, operation_id, lock_id)
        if lock.kind is ClaimKind.SOFT_LOCK and lock.status is ClaimStatus.ACTIVE:
            self._bookings.release(lock.id, self._clock.now())

    def list_mine(self, actor: Actor) -> list[Booking]:
        self._access.require_role(actor, Role.PLAYER)
        return self._bookings.list_for_player(actor.account_id)

    def _owned_lock(self, actor: Actor, operation_id: UUID, lock_id: int) -> SoftLock:
        lock = self._bookings.find_lock(operation_id, for_update=True)
        if lock is None or lock.id != lock_id:
            raise NotFound("The booking attempt was not found.")
        self._authorize(actor, lock)
        return lock

    def _authorize(self, actor: Actor, lock: SoftLock) -> None:
        self._access.require_owner(actor, lock.owner_id)
        if lock.operation is not LockOperation.DIRECT:
            raise Forbidden("The lock belongs to a different operation.")

    def _resume(self, actor: Actor, lock: SoftLock, interval: CourtInterval) -> BookingQuote:
        self._authorize(actor, lock)
        if lock.interval != interval:
            raise Conflict("The lock belongs to a different interval.")
        now = self._clock.now()
        expires_at = self._active_until(lock, now)
        court, venue = self._configuration(interval)
        self._validator.require_available(interval, court, venue, now, validated_claim_id=lock.id)
        return self._quote(lock.id, interval, court, venue, expires_at, now)

    def _configuration(self, interval: CourtInterval) -> tuple[Court, VenueConfig]:
        court = self._courts.get_court(interval.court_id)
        if court is None:
            raise NotFound("The selected court was not found.")
        venue = self._venues.get_venue()
        if venue is None:
            raise SaveFailed("The venue is not configured.")
        return court, venue

    def _quote(
        self,
        lock_id: int,
        interval: CourtInterval,
        court: Court,
        venue: VenueConfig,
        expires_at: datetime,
        now: datetime,
    ) -> BookingQuote:
        return BookingQuote(
            lock_id,
            court.name,
            self._prices.quote(interval, venue),
            expires_at,
            interval.start - self._parameters.cancellation_cutoff,
            now,
        )

    @staticmethod
    def _active_until(lock: SoftLock, now: datetime) -> datetime:
        if lock.kind is not ClaimKind.SOFT_LOCK or lock.status is ClaimStatus.RELEASED:
            raise Conflict("This booking attempt is already closed.")
        if lock.expires_at is None or lock.status is ClaimStatus.EXPIRED or now >= lock.expires_at:
            raise LockExpired("The booking attempt has expired.")
        return lock.expires_at
