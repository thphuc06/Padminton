"""RecruitmentService: recruitment posts with court holds (PA3 C8; F06: UC-08, UC-18;
FR-30-FR-35; BR-07, BR-09, BR-10, BR-13, BR-17-BR-19, BR-22; Figure 4.4c).

createPost and editPost run in the request's transaction; every failure leaves no post, no hold
and no image row (UC-08 post-conditions). Images are checked in memory first and written to
storage only once every other check has passed; if anything fails after an upload, the uploaded
objects are deleted again (an object that cannot be deleted is logged by path). Join requests
(F08) and the conversion to a booking (F09) are not here, but an edit already applies their
rules on existing rows (BR-22, FR-46, BR-18).
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, Role
from app.domain.errors import FieldError, HoldLimitReached, InvalidInput, NotFound, SaveFailed
from app.domain.policy_parameters import PolicyParameters
from app.domain.pricing import PricePolicy
from app.domain.recruitment import (
    MAX_IMAGES,
    ImageFile,
    PostRecord,
    PostState,
    check_hold_window,
    plan_edit,
    post_state,
    validate_images,
    validate_post_details,
)
from app.services.claim_service import ClaimService
from app.services.ports import (
    ClaimStore,
    ImageStore,
    ImageStoreError,
    NewPostImage,
    PostRepository,
    UnitOfWork,
    VenueRepository,
)

logger = logging.getLogger(__name__)

IMAGE_FOLDER = "posts"


@dataclass(frozen=True)
class PostView:
    """A post as shown to the viewer: stored facts, statuses by server time, host flag."""

    post: PostRecord
    state: PostState
    is_host: bool


@dataclass(frozen=True)
class HoldPreview:
    """What publishing would hold (M-03 control 8): deadline and price by the server."""

    court_id: int
    start: datetime
    end: datetime
    expires_at: datetime
    total_price: int
    valid_holds: int
    hold_limit: int


@dataclass(frozen=True)
class EditResult:
    view: PostView
    # Storage objects of removed images; delete them after the transaction commits, so a
    # failed commit never leaves a post pointing at a deleted file.
    removed_paths: tuple[str, ...]


class RecruitmentService:
    def __init__(
        self,
        posts: PostRepository,
        claims: ClaimService,
        holds: ClaimStore,
        venues: VenueRepository,
        images: ImageStore,
        uow: UnitOfWork,
        access: AccessPolicy,
        clock: Clock,
        parameters: PolicyParameters,
    ) -> None:
        self._posts = posts
        self._claims = claims
        self._holds = holds
        self._venues = venues
        self._images = images
        self._uow = uow
        self._access = access
        self._clock = clock
        self._parameters = parameters

    # --- UC-08 Create recruitment post with court hold ----------------------------------------

    def create_post(
        self,
        actor: Actor,
        court_id: int,
        start: datetime,
        end: datetime,
        fields: Mapping[str, object],
        images: Sequence[bytes],
    ) -> PostView:
        """Create one Recruiting post and one valid hold together (FR-31, AC-26).

        Order (Figure 4.4c, PA3 Section 4.2.6): fields and images, venue and host locks, hold
        limit L (BR-09), interval (UC-14), hold window (BR-07), then the hold, the post and its
        images. The host lock serializes posts of one host, so parallel posts cannot exceed L.
        """
        self._access.require_role(actor, Role.PLAYER)
        details = validate_post_details(fields)
        files = validate_images(images)
        now = self._clock.now()

        self._uow.lock_venue("share")
        self._uow.lock_account(actor.account_id)
        limit = self._parameters.max_valid_holds_per_host
        if self._holds.count_valid_holds(actor.account_id, now) >= limit:
            raise HoldLimitReached(
                f"You already hold {limit} courts for recruitment posts; "
                "wait until one is booked or expires."
            )
        interval = self._claims.check_interval(court_id, start, end, now)
        deadline = check_hold_window(now, interval.start, self._parameters)
        claim_id = self._claims.place(
            NewClaim(
                court_id=court_id,
                owner_id=actor.account_id,
                interval=interval,
                kind=ClaimKind.TEMPORARY_HOLD,
                created_at=now,
                expires_at=deadline,
            ),
            now,
        )
        post_id = self._posts.insert_post(claim_id, details, now)
        self._store_images(post_id, files, list(range(1, len(files) + 1)), now)
        return self._view(post_id, actor, now)

    def preview_hold(
        self, actor: Actor, court_id: int, start: datetime, end: datetime
    ) -> HoldPreview:
        """The hold a post would get now: deadline, price and the host's valid holds (M-03).

        Read-only: the same interval and window checks as create_post, nothing is written.
        """
        self._access.require_role(actor, Role.PLAYER)
        now = self._clock.now()
        self._uow.lock_venue("share")
        venue = self._venues.get_venue()  # the price list of the quote (BR-05)
        if venue is None:
            raise NotFound("The venue is not configured.")
        interval = self._claims.check_interval(court_id, start, end, now)
        deadline = check_hold_window(now, interval.start, self._parameters)
        quote = PricePolicy(self._parameters.slot_length).quote(interval, venue)
        return HoldPreview(
            court_id=court_id,
            start=interval.start,
            end=interval.end,
            expires_at=deadline,
            total_price=quote.total,
            valid_holds=self._holds.count_valid_holds(actor.account_id, now),
            hold_limit=self._parameters.max_valid_holds_per_host,
        )

    # --- Reading (FR-32) -----------------------------------------------------------------------

    def get_post(self, actor: Actor | None, post_id: int) -> PostView:
        """Public: guests may read a post (BR-16); the view never contains contact data."""
        return self._view(post_id, actor, self._clock.now())

    def list_own_posts(self, actor: Actor) -> list[PostView]:
        """The posts the player hosts, latest session first (M-05 "My hosted matches")."""
        self._access.require_role(actor, Role.PLAYER)
        now = self._clock.now()
        return [
            PostView(post=post, state=post_state(post, now), is_host=True)
            for post in self._posts.list_by_host(actor.account_id)
        ]

    # --- UC-18 Edit recruitment post -----------------------------------------------------------

    def edit_post(
        self,
        actor: Actor,
        post_id: int,
        changes: Mapping[str, object],
        images: Sequence[bytes],
        remove_image_ids: Sequence[int],
    ) -> EditResult:
        """Change the permitted fields and images atomically (FR-35, BR-22, AC-31-AC-34).

        The post row lock serializes edits with approvals (F08) and conversion (F09), so the
        checks below see the committed q, r and court status.
        """
        now = self._clock.now()
        # A post that could be locked exists in this transaction; read it only then.
        post = self._posts.get(post_id) if self._uow.lock_post(post_id) else None
        if post is None:
            raise NotFound("Recruitment post not found.")
        self._access.require_owner(actor, post.host_id)  # only the host (NFR-11)

        plan = plan_edit(post, changes, now)
        own_ids = {image.id for image in post.images}
        removed = set(remove_image_ids)
        if not removed <= own_ids:
            raise InvalidInput(
                [
                    FieldError(
                        "remove_image_ids", "not_found", "An image to remove is not on this post."
                    )
                ]
            )
        kept = [image for image in post.images if image.id not in removed]
        files = validate_images(images, kept=len(kept))

        if plan.changed or files or removed:
            self._posts.update_details(post_id, plan.details, now)
        if plan.invalidate_outside is not None:
            self._posts.invalidate_pending(post_id, now, plan.invalidate_outside)
        if plan.invalidate_all_pending:
            self._posts.invalidate_pending(post_id, now, None)
        if plan.booking_headcount is not None:
            self._posts.raise_booking_headcount(post.claim.id, plan.booking_headcount)

        removed_paths = self._posts.delete_images(post_id, sorted(removed)) if removed else []
        taken = {image.position for image in kept}
        free = [position for position in range(1, MAX_IMAGES + 1) if position not in taken]
        self._store_images(post_id, files, free[: len(files)], now)
        return EditResult(view=self._view(post_id, actor, now), removed_paths=tuple(removed_paths))

    # --- helpers -------------------------------------------------------------------------------

    def _store_images(
        self, post_id: int, files: Sequence[ImageFile], positions: Sequence[int], now: datetime
    ) -> None:
        """Upload new objects and save their rows; on any failure delete what was uploaded."""
        uploaded: list[str] = []
        try:
            rows: list[NewPostImage] = []
            for position, image in zip(positions, files, strict=True):
                path = f"{IMAGE_FOLDER}/{uuid4().hex}.{image.extension}"
                self._images.upload(path, image.data, image.content_type)
                uploaded.append(path)
                rows.append(
                    NewPostImage(
                        position=position,
                        path=path,
                        content_type=image.content_type,
                        size_bytes=len(image.data),
                    )
                )
            if rows:
                self._posts.insert_images(post_id, rows, now)
        except ImageStoreError:
            self._discard(uploaded)
            raise SaveFailed("The images could not be saved. Please try again.") from None
        except BaseException:
            self._discard(uploaded)
            raise

    def _discard(self, paths: Sequence[str]) -> None:
        if not paths:
            return
        try:
            self._images.delete(paths)
        except ImageStoreError:
            # No post refers to these objects; the log names them so they can be deleted by
            # hand (the local reset empties the whole bucket).
            logger.warning("Could not delete uploaded image(s) after a failure: %s", list(paths))

    def _view(self, post_id: int, actor: Actor | None, now: datetime) -> PostView:
        post = self._posts.get(post_id)
        if post is None:
            raise NotFound("Recruitment post not found.")
        return PostView(
            post=post,
            state=post_state(post, now),
            is_host=actor is not None and actor.account_id == post.host_id,
        )
