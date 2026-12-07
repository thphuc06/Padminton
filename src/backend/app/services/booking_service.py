"""Direct booking (UC-05), external booking (UC-17), hold conversion (UC-15, F09) and
cancellation (UC-06)."""

from datetime import datetime
from uuid import UUID

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.booking import (
    MAX_HEADCOUNT,
    Booking,
    BookingQuote,
    ExternalCustomer,
    HoldQuote,
    LockOperation,
    SoftLock,
)
from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, ClaimStatus, Role
from app.domain.errors import (
    CancellationDeadlinePassed,
    Conflict,
    FieldError,
    Forbidden,
    HoldConverted,
    HoldExpired,
    IntervalTaken,
    InvalidInput,
    LockExpired,
    NotFound,
    PriceChanged,
)
from app.domain.interval import CourtInterval
from app.domain.policy_parameters import PolicyParameters
from app.domain.pricing import PricePolicy
from app.domain.recruitment import PostRecord
from app.domain.venue import VenueConfig
from app.services.claim_service import ClaimService
from app.services.ports import (
    BookingAttemptExists,
    BookingRepository,
    ClaimStore,
    CourtRepository,
    PostRepository,
    UnitOfWork,
    VenueRepository,
)


class BookingService:
    def __init__(
        self,
        bookings: BookingRepository,
        claims: ClaimService,
        claim_store: ClaimStore,
        courts: CourtRepository,
        venues: VenueRepository,
        posts: PostRepository,
        transaction: UnitOfWork,
        access: AccessPolicy,
        clock: Clock,
        parameters: PolicyParameters,
    ) -> None:
        self._bookings = bookings
        self._claims = claims
        self._claim_store = claim_store
        self._courts = courts
        self._venues = venues
        self._posts = posts
        self._transaction = transaction
        self._access = access
        self._clock = clock
        self._parameters = parameters
        self._prices = PricePolicy(parameters.slot_length)

    def start_direct(
        self, actor: Actor, operation_id: UUID, court_id: int, start: datetime, end: datetime
    ) -> BookingQuote:
        self._access.require_role(actor, Role.PLAYER)
        return self._start(actor, operation_id, court_id, start, end, LockOperation.DIRECT)

    def start_external(
        self, actor: Actor, operation_id: UUID, court_id: int, start: datetime, end: datetime
    ) -> BookingQuote:
        self._access.require_role(actor, Role.ADMIN)
        return self._start(actor, operation_id, court_id, start, end, LockOperation.EXTERNAL)

    def _start(
        self,
        actor: Actor,
        operation_id: UUID,
        court_id: int,
        start: datetime,
        end: datetime,
        operation: LockOperation,
    ) -> BookingQuote:
        self._transaction.lock_venue("share")
        existing = self._bookings.find_lock(operation_id)
        if existing is not None:
            return self._resume(actor, existing, court_id, start, end, operation)

        now = self._clock.now()
        interval = self._claims.check_interval(court_id, start, end, now)
        expiry = min(now + self._parameters.soft_lock_duration, interval.start)
        claim = NewClaim(court_id, actor.account_id, interval, ClaimKind.SOFT_LOCK, now, expiry)
        try:
            # The claim and operation ID must either both be written or both roll back.
            with self._transaction.savepoint():
                lock_id = self._claims.place(claim, now)
                self._bookings.add_lock(lock_id, operation_id, operation)
        except (IntervalTaken, BookingAttemptExists):
            # A replay may have committed while we waited on the exclusion or unique constraint.
            existing = self._bookings.find_lock(operation_id)
            if existing is not None:
                return self._resume(actor, existing, court_id, start, end, operation)
            raise IntervalTaken() from None

        return self._quote(lock_id, interval, expiry, now)

    def confirm_direct(
        self, actor: Actor, operation_id: UUID, lock_id: int, headcount: int, accepted_total: int
    ) -> Booking:
        self._access.require_role(actor, Role.PLAYER)
        return self._confirm(
            actor, operation_id, lock_id, headcount, accepted_total, LockOperation.DIRECT
        )

    def confirm_external(
        self,
        actor: Actor,
        operation_id: UUID,
        lock_id: int,
        headcount: int,
        accepted_total: int,
        customer: ExternalCustomer,
    ) -> Booking:
        self._access.require_role(actor, Role.ADMIN)
        return self._confirm(
            actor,
            operation_id,
            lock_id,
            headcount,
            accepted_total,
            LockOperation.EXTERNAL,
            customer,
        )

    def _confirm(
        self,
        actor: Actor,
        operation_id: UUID,
        lock_id: int,
        headcount: int,
        accepted_total: int,
        operation: LockOperation,
        customer: ExternalCustomer | None = None,
    ) -> Booking:
        self._transaction.lock_venue("share")
        lock = self._owned_lock(actor, operation_id, lock_id, operation)
        if operation is LockOperation.EXTERNAL and lock.kind is ClaimKind.BOOKING:
            return self._get_booking(lock.id)
        now = self._clock.now()
        self._active_until(lock, now)
        interval = lock.interval
        # The still-active, locked claim is the only occupant by the exclusion constraint.
        # Recheck BR-03 and current configuration before converting that same row.
        self._claims.check_interval(interval.court_id, interval.start, interval.end, now)
        if type(headcount) is not int or not 1 <= headcount <= MAX_HEADCOUNT:
            raise InvalidInput(
                [
                    FieldError(
                        "headcount", "invalid_headcount", "Enter a supported positive integer."
                    )
                ]
            )
        price = self._prices.quote(interval, self._venue())
        if price.total != accepted_total:
            raise PriceChanged(price)
        if not self._claim_store.convert_to_booking(lock.id, ClaimKind.SOFT_LOCK, now):
            raise LockExpired("The booking attempt has expired.")
        return self._bookings.confirm(lock, headcount, price.total, now, customer)

    def release_attempt(self, actor: Actor, operation_id: UUID, lock_id: int) -> None:
        self._access.require_role(actor, Role.PLAYER)
        self._release(actor, operation_id, lock_id, LockOperation.DIRECT)

    def release_external(self, actor: Actor, operation_id: UUID, lock_id: int) -> None:
        self._access.require_role(actor, Role.ADMIN)
        self._release(actor, operation_id, lock_id, LockOperation.EXTERNAL)

    def _release(
        self, actor: Actor, operation_id: UUID, lock_id: int, operation: LockOperation
    ) -> None:
        lock = self._owned_lock(actor, operation_id, lock_id, operation)
        if lock.kind is ClaimKind.SOFT_LOCK and lock.status is ClaimStatus.ACTIVE:
            self._claim_store.release_soft_lock(lock.id, self._clock.now())

    def list_mine(self, actor: Actor) -> list[Booking]:
        self._access.require_role(actor, Role.PLAYER)
        return self._bookings.list_for_player(actor.account_id)

    def list_external(self, actor: Actor, start: datetime, end: datetime) -> list[Booking]:
        self._access.require_role(actor, Role.ADMIN)
        return self._bookings.list_external(start, end)

    def admin_details(self, actor: Actor, booking_id: int) -> Booking:
        self._access.require_role(actor, Role.ADMIN)
        return self._get_booking(booking_id)

    def cancellation_details(self, actor: Actor, booking_id: int) -> Booking:
        booking = self._get_booking(booking_id)
        self._access.authorize_cancellation(actor, booking.source, booking.owner_id)
        return booking

    def cancel_booking(self, actor: Actor, booking_id: int) -> Booking:
        booking = self.cancellation_details(actor, booking_id)
        if booking.post_id is not None:
            self._transaction.lock_post(booking.post_id)
        self._transaction.lock_claim(booking_id)

        # Another request may have canceled it while this one was waiting for the lock.
        booking = self.cancellation_details(actor, booking_id)
        if booking.status is ClaimStatus.CANCELED:
            return booking
        now = self._clock.now()
        if not booking.can_cancel(now, self._parameters.cancellation_cutoff):
            raise CancellationDeadlinePassed("The cancellation deadline has passed.")
        self._bookings.cancel(booking.id, actor.account_id, now)
        self._claim_store.cancel_booking(booking.id)
        if booking.post_id is not None:
            self._posts.invalidate_pending(booking.post_id, now, outside=None)
        return self._get_booking(booking_id)

    # --- F09: confirm a recruitment post's hold as its court booking (UC-15) ---------------

    def hold_quote(self, actor: Actor, post_id: int) -> HoldQuote:
        """UC-15 step 1: the current quote of the hold, with p prefilled as h + q (FR-47).

        Read only. The conversion checks everything again (UC-15 step 3)."""
        self._access.require_role(actor, Role.PLAYER)
        post = self._posts.get(post_id)
        if post is None:
            raise NotFound("Post not found.")
        self._access.require_owner(actor, post.host_id)
        now = self._clock.now()
        if post.claim.kind is ClaimKind.BOOKING:
            raise HoldConverted("The court of this post is already booked.")
        expires_at = self._valid_hold_until(post, now)
        return HoldQuote(
            post_id=post.id,
            court_id=post.court_id,
            court_name=post.court_name,
            price=self._prices.quote(self._hold_interval(post), self._venue()),
            min_headcount=self._min_headcount(post),
            expires_at=expires_at,
            cancellation_deadline=post.claim.start - self._parameters.cancellation_cutoff,
            server_time=now,
        )

    def convert_hold(
        self,
        actor: Actor,
        post_id: int,
        court_id: int,
        start: datetime,
        end: datetime,
        headcount: int,
        accepted_total: int,
    ) -> tuple[Booking, bool]:
        """UC-15: replace the post's hold with exactly one linked booking (FR-47-FR-49, BR-15).

        Checks follow PA4 DT-3: host (R3), already converted (R4), hold deadline (R5), exact
        court and interval (R6), p >= h + q (R7), accepted quote (R8). A court suspended after
        the hold was created does not block the conversion (R2, AC-45e), so UC-14's court
        checks are not applied: the hold already occupies the interval (ADR-003).
        Returns the booking and whether it was created now (False for a repeated submission).
        """
        self._access.require_role(actor, Role.PLAYER)
        # Lock order Venue (share) -> Post (PA3 Section 4.2.6): the price and the post are read
        # under the locks, so a price change or an approval cannot interleave.
        self._transaction.lock_venue("share")
        post = self._posts.get(post_id) if self._transaction.lock_post(post_id) else None
        if post is None:
            raise NotFound("Post not found.")
        self._access.require_owner(actor, post.host_id)  # R3, NFR-11
        if post.claim.kind is ClaimKind.BOOKING:
            # R4, AC-46: a repeated submission returns the booking already created from this
            # hold, even after the former deadline or a later cancellation (PA3 Section 4.6).
            return self._get_booking(post.claim.id), False
        now = self._clock.now()
        self._valid_hold_until(post, now)  # R5, AC-47
        hold = self._hold_interval(post)
        if court_id != hold.court_id:  # R6, AC-45c
            raise InvalidInput(
                [FieldError("court_id", "not_hold_interval", "Use the court of the hold.")]
            )
        if (start, end) != (hold.start, hold.end):
            raise InvalidInput(
                [FieldError("start", "not_hold_interval", "Use the entire interval of the hold.")]
            )
        needed = self._min_headcount(post)  # R7, BR-18
        if type(headcount) is not int or headcount < needed:
            raise InvalidInput(
                [
                    FieldError(
                        "headcount",
                        "below_planned",
                        f"The headcount must be at least h + q = {needed}.",
                    )
                ]
            )
        if headcount > MAX_HEADCOUNT:
            raise InvalidInput(
                [FieldError("headcount", "out_of_range", "Enter at most 32,767 people.")]
            )
        price = self._prices.quote(hold, self._venue())
        if price.total != accepted_total:  # R8, AC-48
            raise PriceChanged(price)
        # BR-15: convert the same claim row in place, no soft lock (FR-48). The update checks
        # the deadline again in SQL, so the hold cannot expire between the check and the write.
        if not self._claim_store.convert_to_booking(post.claim.id, ClaimKind.TEMPORARY_HOLD, now):
            raise HoldExpired("The hold has expired.")
        return self._bookings.confirm_conversion(post.claim.id, headcount, price.total, now), True

    @staticmethod
    def _hold_interval(post: PostRecord) -> CourtInterval:
        return CourtInterval(post.court_id, post.claim.start, post.claim.end)

    @staticmethod
    def _min_headcount(post: PostRecord) -> int:
        return post.details.host_group_headcount + post.approved_headcount

    @staticmethod
    def _valid_hold_until(post: PostRecord, now: datetime) -> datetime:
        claim = post.claim
        if claim.status is not ClaimStatus.ACTIVE or claim.expires_at is None:
            raise HoldExpired("The hold has expired.")
        if now >= claim.expires_at:  # BR-08: at the deadline the hold no longer counts
            raise HoldExpired("The hold has expired.")
        return claim.expires_at

    def _get_booking(self, booking_id: int) -> Booking:
        booking = self._bookings.get_booking(booking_id)
        if booking is None:
            raise NotFound("The booking was not found.")
        return booking

    def _owned_lock(
        self, actor: Actor, operation_id: UUID, lock_id: int, operation: LockOperation
    ) -> SoftLock:
        lock = self._bookings.find_lock(operation_id)
        if lock is None or lock.id != lock_id:
            raise NotFound("The booking attempt was not found.")
        self._authorize(actor, lock, operation)
        self._transaction.lock_claim(lock_id)
        current = self._bookings.find_lock(operation_id)
        if current is None or current.id != lock_id:
            raise NotFound("The booking attempt was not found.")
        return current

    def _authorize(self, actor: Actor, lock: SoftLock, operation: LockOperation) -> None:
        self._access.require_owner(actor, lock.owner_id)
        if lock.operation is not operation:
            raise Forbidden("The lock belongs to a different operation.")

    def _resume(
        self,
        actor: Actor,
        lock: SoftLock,
        court_id: int,
        start: datetime,
        end: datetime,
        operation: LockOperation,
    ) -> BookingQuote:
        self._authorize(actor, lock, operation)
        interval = lock.interval
        if (interval.court_id, interval.start, interval.end) != (court_id, start, end):
            raise Conflict("The lock belongs to a different interval.")
        now = self._clock.now()
        expiry = self._active_until(lock, now)
        self._claims.check_interval(court_id, start, end, now)
        return self._quote(lock.id, interval, expiry, now)

    def _venue(self) -> VenueConfig:
        venue = self._venues.get_venue()
        if venue is None:
            raise NotFound("The venue is not configured.")
        return venue

    def _quote(
        self, lock_id: int, interval: CourtInterval, expires_at: datetime, now: datetime
    ) -> BookingQuote:
        court = self._courts.get_court(interval.court_id)
        if court is None:
            raise NotFound("The selected court was not found.")
        return BookingQuote(
            lock_id,
            court.name,
            self._prices.quote(interval, self._venue()),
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
