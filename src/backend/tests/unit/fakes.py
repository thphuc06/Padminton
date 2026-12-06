"""In-memory fakes of the service ports (docs/test/test-conventions.md, "Unit tests")."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID, uuid4

from app.domain.account import AccountProfile, Registration
from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, ClaimStatus, JoinRequestStatus, Role, SkillLevel
from app.domain.recruitment import PostClaim, PostDetails, PostImage, PostRecord, SkillRange
from app.domain.schedule import CourtOccupancy
from app.domain.venue import Court, VenueConfig
from app.repositories.unit_of_work import LockOrderError
from app.services.ports import (
    ClaimOverlap,
    EmailAlreadyRegistered,
    ImageStoreError,
    NewPostImage,
    VenueLockMode,
)


class FakeAccounts:
    """AccountRepository over a dict; records every update for assertions."""

    def __init__(self) -> None:
        self.profiles: dict[UUID, AccountProfile] = {}
        self.updates: list[dict[str, object]] = []

    def add(self, profile: AccountProfile) -> AccountProfile:
        self.profiles[profile.account_id] = profile
        return profile

    def get_role(self, account_id: UUID) -> Role | None:
        profile = self.profiles.get(account_id)
        return profile.role if profile else None

    def get_profile(self, account_id: UUID) -> AccountProfile | None:
        return self.profiles.get(account_id)

    def update_profile(
        self,
        account_id: UUID,
        *,
        phone: str | None,
        skill_level: SkillLevel | None,
        updated_at: datetime,
    ) -> None:
        self.updates.append(
            {"id": account_id, "phone": phone, "skill_level": skill_level, "at": updated_at}
        )
        current = self.profiles[account_id]
        self.profiles[account_id] = replace(
            current,
            phone=phone if phone is not None else current.phone,
            skill_level=skill_level if skill_level is not None else current.skill_level,
        )


class FakeIdentityProvider:
    """IdentityProvider that behaves like Supabase Auth plus the profile trigger."""

    def __init__(self, accounts: FakeAccounts, created_at: datetime) -> None:
        self._accounts = accounts
        self._created_at = created_at
        self.calls: list[Registration] = []
        self.fail_with: Exception | None = None
        self.create_profile = True

    def create_identity(self, registration: Registration) -> UUID:
        self.calls.append(registration)
        if self.fail_with is not None:
            raise self.fail_with
        if any(p.email == registration.email for p in self._accounts.profiles.values()):
            raise EmailAlreadyRegistered("email_exists")
        account_id = uuid4()
        if self.create_profile:
            self._accounts.add(
                AccountProfile(
                    account_id=account_id,
                    email=registration.email,
                    display_name=registration.display_name,
                    role=Role.PLAYER,  # the trigger never reads a role from the client
                    phone=registration.phone,
                    skill_level=registration.skill_level,
                    created_at=self._created_at,
                )
            )
        return account_id


def player(created_at: datetime, *, role: Role = Role.PLAYER) -> AccountProfile:
    return AccountProfile(
        account_id=uuid4(),
        email="lan.anh@example.com",
        display_name="Lan Anh",
        role=role,
        phone="0901000001" if role is Role.PLAYER else None,
        skill_level=SkillLevel.AVERAGE if role is Role.PLAYER else None,
        created_at=created_at,
    )


class FakeVenues:
    def __init__(self, venue: VenueConfig | None) -> None:
        self.venue = venue

    def get_venue(self) -> VenueConfig | None:
        return self.venue


class FakeCourts:
    def __init__(self, courts: list[Court]) -> None:
        self.courts = courts

    def list_courts(self) -> list[Court]:
        return list(self.courts)

    def get_court(self, court_id: int) -> Court | None:
        return next((c for c in self.courts if c.id == court_id), None)


@dataclass
class StoredClaim:
    id: int
    court_id: int
    owner_id: UUID
    start: datetime
    end: datetime
    kind: ClaimKind
    status: ClaimStatus
    expires_at: datetime | None


class FakeClaimStore:
    """ClaimStore that behaves like court_claims and its exclusion constraint.

    As in PostgreSQL, the overlap check looks only at the stored status: a hold or soft lock
    whose expiry has passed still blocks until expire_stale marks it expired.
    """

    def __init__(self) -> None:
        self.rows: list[StoredClaim] = []
        self.calls: list[str] = []

    def add(
        self,
        *,
        court_id: int,
        owner_id: UUID,
        start: datetime,
        end: datetime,
        kind: ClaimKind,
        status: ClaimStatus,
        expires_at: datetime | None,
    ) -> StoredClaim:
        """Store a claim as it is in the database, e.g. an elapsed hold still marked active."""
        row = StoredClaim(
            id=len(self.rows) + 1,
            court_id=court_id,
            owner_id=owner_id,
            start=start,
            end=end,
            kind=kind,
            status=status,
            expires_at=expires_at,
        )
        self.rows.append(row)
        return row

    def expire_stale(self, court_id: int, start: datetime, end: datetime, now: datetime) -> int:
        self.calls.append("expire_stale")
        changed = 0
        for row in self.rows:
            if (
                row.court_id == court_id
                and row.status is ClaimStatus.ACTIVE
                and row.kind is not ClaimKind.BOOKING
                and row.expires_at is not None
                and row.expires_at <= now
                and row.start < end
                and start < row.end
            ):
                row.status = ClaimStatus.EXPIRED
                changed += 1
        return changed

    def insert(self, claim: NewClaim) -> int:
        self.calls.append("insert")
        start, end = claim.interval.start, claim.interval.end
        if any(
            row.court_id == claim.court_id
            and row.status is ClaimStatus.ACTIVE
            and row.start < end
            and start < row.end
            for row in self.rows
        ):
            raise ClaimOverlap("ex_court_claims_no_overlap")
        row = self.add(
            court_id=claim.court_id,
            owner_id=claim.owner_id,
            start=start,
            end=end,
            kind=claim.kind,
            status=ClaimStatus.ACTIVE,
            expires_at=claim.expires_at,
        )
        return row.id

    def count_valid_holds(self, owner_id: UUID, now: datetime) -> int:
        return sum(
            1
            for row in self.rows
            if row.owner_id == owner_id
            and row.kind is ClaimKind.TEMPORARY_HOLD
            and row.status is ClaimStatus.ACTIVE
            and row.expires_at is not None
            and now < row.expires_at
        )


_LOCK_RANK = {"venue": 1, "account": 2, "post": 3}


class FakeUnitOfWork:
    """UnitOfWork that records the locks taken and enforces the same rules as the SQL one (order
    Venue -> Account -> Post, no share-to-update upgrade), so a service test fails on a
    deadlock-prone order."""

    def __init__(self, existing_posts: set[int] | None = None) -> None:
        self.locks: list[str] = []
        # Not `or set()`: an empty set passed in must stay the same object (shared with a
        # FakePostRepository that adds the posts it creates).
        self.existing_posts = existing_posts if existing_posts is not None else set()
        self._highest = 0
        self._venue_mode: VenueLockMode | None = None

    def _enter(self, kind: str, label: str) -> None:
        rank = _LOCK_RANK[kind]
        if rank < self._highest:
            raise LockOrderError(f"{kind} lock requested after a later lock")
        self._highest = rank
        self.locks.append(label)

    @property
    def venue_locked(self) -> bool:
        return self._venue_mode is not None

    def lock_venue(self, mode: VenueLockMode) -> None:
        if mode == "update" and self._venue_mode == "share":
            raise LockOrderError("venue share lock upgraded to update; take update first")
        self._enter("venue", f"venue:{mode}")
        if self._venue_mode != "update":
            self._venue_mode = mode

    def lock_account(self, account_id: UUID) -> None:
        self._enter("account", f"account:{account_id}")

    def lock_post(self, post_id: int) -> bool:
        self._enter("post", f"post:{post_id}")
        return post_id in self.existing_posts


class FakeClaims:
    """ClaimRepository over a list; records every query window for assertions."""

    def __init__(self, occupancies: list[CourtOccupancy] | None = None) -> None:
        self.occupancies = occupancies or []
        self.queries: list[tuple[list[int], datetime, datetime]] = []

    def list_occupancies(
        self, court_ids: Sequence[int], start: datetime, end: datetime
    ) -> list[CourtOccupancy]:
        self.queries.append((list(court_ids), start, end))
        return [
            o
            for o in self.occupancies
            if o.court_id in court_ids and o.start < end and start < o.end
        ]


class FakeImageStore:
    """ImageStore over a dict. `fail_upload_at` makes the n-th upload (1-based) fail."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.deleted: list[str] = []
        self.upload_calls = 0
        self.fail_upload_at: int | None = None
        self.fail_delete = False

    def upload(self, path: str, data: bytes, content_type: str) -> None:
        self.upload_calls += 1
        if self.fail_upload_at == self.upload_calls:
            raise ImageStoreError("upload failed: HTTP 503")
        if path in self.objects:  # the real store never overwrites (x-upsert: false)
            raise ImageStoreError("upload failed: HTTP 409")
        self.objects[path] = (data, content_type)

    def delete(self, paths: Sequence[str]) -> None:
        if self.fail_delete:
            raise ImageStoreError("delete failed: HTTP 503")
        for path in paths:
            self.objects.pop(path, None)
            self.deleted.append(path)


@dataclass
class StoredPost:
    id: int
    claim_id: int
    details: PostDetails
    approved_headcount: int
    created_at: datetime
    updated_at: datetime | None
    images: list[PostImage]
    booking_headcount: int | None = None


@dataclass
class StoredRequest:
    id: int
    post_id: int
    status: JoinRequestStatus
    skill_snapshot: int
    group_skill_min: int
    group_skill_max: int
    decided_at: datetime | None = None


class FakePostRepository:
    """PostRepository over lists; the claim facts come from a FakeClaimStore, as the SQL
    repository joins court_claims. `ids` is shared with FakeUnitOfWork.existing_posts."""

    def __init__(
        self, claims: FakeClaimStore, courts: FakeCourts, host_names: dict[UUID, str]
    ) -> None:
        self._claims = claims
        self._courts = courts
        self._host_names = host_names
        self.posts: dict[int, StoredPost] = {}
        self.requests: list[StoredRequest] = []
        self.ids: set[int] = set()
        self.fail_insert_images = False
        self._next_image_id = 1

    def insert_post(self, claim_id: int, details: PostDetails, created_at: datetime) -> int:
        post_id = len(self.posts) + 1
        self.posts[post_id] = StoredPost(post_id, claim_id, details, 0, created_at, None, [])
        self.ids.add(post_id)
        return post_id

    def insert_images(
        self, post_id: int, images: Sequence[NewPostImage], created_at: datetime
    ) -> None:
        if self.fail_insert_images:
            raise RuntimeError("insert into post_images failed")
        stored = self.posts[post_id].images
        for image in images:
            if any(existing.position == image.position for existing in stored):
                raise RuntimeError("uq_post_images_position")
            stored.append(
                PostImage(id=self._next_image_id, position=image.position, path=image.path)
            )
            self._next_image_id += 1
        stored.sort(key=lambda i: i.position)

    def _record(self, stored: StoredPost) -> PostRecord:
        claim = next(row for row in self._claims.rows if row.id == stored.claim_id)
        court = self._courts.get_court(claim.court_id)
        assert court is not None
        return PostRecord(
            id=stored.id,
            host_id=claim.owner_id,
            host_name=self._host_names[claim.owner_id],
            court_id=claim.court_id,
            court_name=court.name,
            claim=PostClaim(
                id=claim.id,
                kind=claim.kind,
                status=claim.status,
                start=claim.start,
                end=claim.end,
                expires_at=claim.expires_at,
            ),
            details=stored.details,
            approved_headcount=stored.approved_headcount,
            booking_headcount=stored.booking_headcount,
            images=tuple(stored.images),
            created_at=stored.created_at,
            updated_at=stored.updated_at,
        )

    def get(self, post_id: int) -> PostRecord | None:
        stored = self.posts.get(post_id)
        return self._record(stored) if stored else None

    def list_by_host(self, host_id: UUID) -> list[PostRecord]:
        records = [self._record(stored) for stored in self.posts.values()]
        mine = [record for record in records if record.host_id == host_id]
        return sorted(mine, key=lambda r: (r.claim.start, r.id), reverse=True)

    def update_details(self, post_id: int, details: PostDetails, updated_at: datetime) -> None:
        stored = self.posts[post_id]
        stored.details = details
        stored.updated_at = updated_at

    def delete_images(self, post_id: int, image_ids: Sequence[int]) -> list[str]:
        stored = self.posts[post_id]
        removed = [image for image in stored.images if image.id in image_ids]
        stored.images = [image for image in stored.images if image.id not in image_ids]
        return [image.path for image in removed]

    def invalidate_pending(
        self, post_id: int, decided_at: datetime, outside: SkillRange | None
    ) -> int:
        changed = 0
        for request in self.requests:
            if request.post_id != post_id or request.status is not JoinRequestStatus.PENDING:
                continue
            if outside is not None and (
                outside.low <= request.skill_snapshot <= outside.high
                and request.group_skill_min >= outside.low
                and request.group_skill_max <= outside.high
            ):
                continue
            request.status = JoinRequestStatus.INVALID
            request.decided_at = decided_at
            changed += 1
        return changed

    def raise_booking_headcount(self, claim_id: int, headcount: int) -> None:
        for stored in self.posts.values():
            if stored.claim_id == claim_id and stored.booking_headcount is not None:
                stored.booking_headcount = max(stored.booking_headcount, headcount)
