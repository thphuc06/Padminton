"""Interfaces the services depend on (dependency inversion, PA3 Section 4.6).

Repositories and adapters implement them; unit tests replace them with in-memory fakes
(docs/test/test-conventions.md). Nothing here imports SQL, HTTP or Supabase code.
"""

from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from app.domain.account import AccountProfile, Registration
from app.domain.booking import Booking, ExternalCustomer, LockOperation, SoftLock
from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, JoinRequestStatus, Role, SkillLevel
from app.domain.join_request import JoinDetails, JoinRequest
from app.domain.recruitment import PostDetails, PostRecord, SkillRange
from app.domain.recruitment_board import BoardQuery
from app.domain.schedule import CourtOccupancy
from app.domain.venue import Court, VenueConfig

# --- Identity provider (Supabase Auth Admin API) ------------------------------------------


class IdentityProviderError(Exception):
    """The identity could not be created for a technical reason (network, server error)."""


class EmailAlreadyRegistered(IdentityProviderError):
    """Another identity already uses this e-mail (AC-02a)."""


class EmailRejected(IdentityProviderError):
    """The identity provider rejected the e-mail address format."""


class PasswordRejected(IdentityProviderError):
    """The identity provider rejected the password under its password policy."""


class IdentityProvider(Protocol):
    def create_identity(self, registration: Registration) -> UUID:
        """Create a confirmed identity; the database trigger creates its player profile.

        Raises EmailAlreadyRegistered, EmailRejected, PasswordRejected or
        IdentityProviderError. The password is sent once and never stored or logged by the API.
        """
        ...


# --- Accounts ----------------------------------------------------------------------------


class AccountRepository(Protocol):
    def get_role(self, account_id: UUID) -> Role | None:
        """Role from user_profiles, or None when the identity has no profile."""
        ...

    def get_profile(self, account_id: UUID) -> AccountProfile | None: ...

    def update_profile(
        self,
        account_id: UUID,
        *,
        phone: str | None,
        skill_level: SkillLevel | None,
        updated_at: datetime,
    ) -> None:
        """Update the given values; None leaves a column unchanged."""
        ...


# --- Venue, courts and claims (F02) ----------------------------------------------------------


class VenueRepository(Protocol):
    def get_venue(self) -> VenueConfig | None:
        """The single venue row with its peak-price rules, or None if not configured."""
        ...


class CourtRepository(Protocol):
    def list_courts(self) -> list[Court]:
        """Every court, Active and Suspended, in a stable order."""
        ...

    def get_court(self, court_id: int) -> Court | None: ...


class ClaimRepository(Protocol):
    def list_occupancies(
        self, court_ids: Sequence[int], start: datetime, end: datetime
    ) -> list[CourtOccupancy]:
        """Active claims of these courts that overlap [start, end), without owner data."""
        ...


# --- Court Claims: writing occupancy rights (F03, F05, F06, F09) -----------------------------


class ClaimOverlap(Exception):
    """The database rejected a new claim with ex_court_claims_no_overlap (BR-04, ADR-003)."""


class ClaimStore(Protocol):
    def expire_stale(self, court_id: int, start: datetime, end: datetime, now: datetime) -> int:
        """Mark ACTIVE holds and soft locks of [start, end) on this court with expires_at <= now
        as EXPIRED; return how many changed. Bookings are never touched (ADR-004)."""
        ...

    def insert(self, claim: NewClaim) -> int:
        """Insert an ACTIVE claim and return its id. Raises ClaimOverlap when another ACTIVE
        claim of the court overlaps it; the caller's transaction stays usable."""
        ...

    def count_valid_holds(self, owner_id: UUID, now: datetime) -> int:
        """Recruitment holds of this owner that still block their interval (BR-09)."""
        ...

    def convert_to_booking(self, claim_id: int, kind: ClaimKind, now: datetime) -> bool:
        """Promote one locked, still-valid claim without changing its court or interval."""
        ...

    def release_soft_lock(self, claim_id: int, now: datetime) -> None:
        """Close the locked attempt, distinguishing release from natural expiry."""
        ...

    def cancel_booking(self, claim_id: int) -> None:
        """Release the occupancy of a booking locked by the caller."""
        ...


class BookingAttemptExists(Exception):
    """Another request already inserted the unique operation ID."""


class BookingRepository(Protocol):
    def find_lock(self, operation_id: UUID) -> SoftLock | None: ...

    def add_lock(self, claim_id: int, operation_id: UUID, operation: LockOperation) -> None: ...

    def confirm(
        self,
        lock: SoftLock,
        headcount: int,
        total: int,
        now: datetime,
        customer: ExternalCustomer | None,
    ) -> Booking: ...

    def confirm_conversion(
        self, claim_id: int, headcount: int, total: int, now: datetime
    ) -> Booking:
        """F09: the booking row of a hold just converted in place (same claim id, BR-15).

        No soft lock is involved, so no soft_locks row is touched (FR-48)."""
        ...

    def list_for_player(self, owner_id: UUID) -> list[Booking]: ...

    def list_external(self, start: datetime, end: datetime) -> list[Booking]: ...

    def get_booking(self, booking_id: int) -> Booking | None: ...

    def cancel(self, booking_id: int, canceled_by: UUID, now: datetime) -> None: ...


VenueLockMode = Literal["share", "update"]


class UnitOfWork(Protocol):
    """Row locks on the request's transaction, in the order Venue -> Account -> Post -> Claim
    -> Requests (PA3 Section 4.2.6). Taking an earlier lock after a later one, or upgrading the
    venue lock from share to update, raises."""

    @property
    def venue_locked(self) -> bool:
        """Whether the venues row is locked in this transaction (share or update)."""
        ...

    def lock_venue(self, mode: VenueLockMode) -> None: ...

    def lock_account(self, account_id: UUID) -> None: ...

    def lock_post(self, post_id: int) -> bool:
        """Lock one recruitment post; False when it does not exist."""
        ...

    def lock_claim(self, claim_id: int) -> None: ...

    def savepoint(self) -> AbstractContextManager[None]:
        """Roll back a set of dependent writes without discarding the whole request."""
        ...


# --- Recruitment posts (F06) ----------------------------------------------------------------


class ImageStoreError(Exception):
    """The file storage could not save or delete an object (network or server error)."""


class ImageStore(Protocol):
    """Objects of the post-images bucket (Supabase Storage, PA3 ImageStore)."""

    def upload(self, path: str, data: bytes, content_type: str) -> None:
        """Store a new object; never overwrites. Raises ImageStoreError."""
        ...

    def delete(self, paths: Sequence[str]) -> None:
        """Remove objects; missing ones are ignored. Raises ImageStoreError."""
        ...


@dataclass(frozen=True)
class NewPostImage:
    position: int
    path: str
    content_type: str
    size_bytes: int


class PostRepository(Protocol):
    def insert_post(self, claim_id: int, details: PostDetails, created_at: datetime) -> int:
        """Save a post for its hold claim with q = 0 and return its id."""
        ...

    def insert_images(
        self, post_id: int, images: Sequence[NewPostImage], created_at: datetime
    ) -> None: ...

    def get(self, post_id: int) -> PostRecord | None:
        """The post with its claim, court, host name, images and linked booking headcount."""
        ...

    def list_by_host(self, host_id: UUID) -> list[PostRecord]:
        """Every post of this host, latest session first."""
        ...

    def update_details(self, post_id: int, details: PostDetails, updated_at: datetime) -> None: ...

    def delete_images(self, post_id: int, image_ids: Sequence[int]) -> list[str]:
        """Delete these image rows of the post and return their storage paths."""
        ...

    def invalidate_pending(
        self, post_id: int, decided_at: datetime, outside: SkillRange | None
    ) -> int:
        """Pending requests -> Invalid: those whose skill snapshot or group range falls outside
        `outside` (BR-22), or every Pending request when `outside` is None (FR-46)."""
        ...

    def set_approved_headcount(self, post_id: int, count: int) -> None: ...

    def raise_booking_headcount(self, claim_id: int, headcount: int) -> None:
        """Set the linked booking's headcount to at least this value (BR-18)."""
        ...


class JoinRequestRepository(Protocol):
    def existing_status(self, post_id: int, owner_id: UUID) -> JoinRequestStatus | None: ...

    def insert(self, post_id: int, owner_id: UUID, details: JoinDetails, now: datetime) -> None: ...

    def list_owned(
        self,
        owner_id: UUID,
        post_id: int | None,
        now: datetime,
    ) -> list[JoinRequest]: ...

    def list_for_post(self, post_id: int, now: datetime) -> list[JoinRequest]: ...

    def get_for_decision(
        self,
        post_id: int,
        request_id: int,
        now: datetime,
    ) -> JoinRequest | None: ...

    def decide(self, request_id: int, status: JoinRequestStatus, now: datetime) -> None: ...


class BoardRepository(Protocol):
    def search(self, query: BoardQuery) -> list[PostRecord]:
        """The posts accepting requests at query.now that match every filter, in the query's
        order (F07: FR-36-FR-38)."""
        ...
