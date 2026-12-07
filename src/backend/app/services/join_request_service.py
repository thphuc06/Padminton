"""UC-10 submission and UC-11 review. Post locks serialize join operations and post edits."""

from datetime import datetime

from app.core.clock import Clock
from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import JoinRequestStatus, Role, SkillLevel
from app.domain.errors import Forbidden, NotFound
from app.domain.join_request import (
    InsufficientPlaces,
    JoinRequest,
    ReapplicationDenied,
    RecruitmentUnavailable,
    RequestExists,
    validate_join,
)
from app.domain.recruitment import PostRecord, RecruitmentStatus, post_state
from app.services.ports import AccountRepository, JoinRequestRepository, PostRepository, UnitOfWork


class JoinRequestService:
    def __init__(
        self,
        requests: JoinRequestRepository,
        posts: PostRepository,
        accounts: AccountRepository,
        transaction: UnitOfWork,
        access: AccessPolicy,
        clock: Clock,
    ) -> None:
        self._requests = requests
        self._posts = posts
        self._accounts = accounts
        self._transaction = transaction
        self._access = access
        self._clock = clock

    def submit(
        self,
        actor: Actor,
        post_id: int,
        group_size: int,
        low: SkillLevel | None,
        high: SkillLevel | None,
        message: str | None,
    ) -> tuple[JoinRequest, datetime]:
        self._access.require_role(actor, Role.PLAYER)
        post = self._locked_post(post_id)
        if actor.account_id == post.host_id:
            raise Forbidden("You cannot join your own post.")
        now = self._clock.now()
        if post_state(post, now).recruitment is not RecruitmentStatus.RECRUITING:
            raise RecruitmentUnavailable("This post no longer accepts requests.")
        self._posts.invalidate_pending(post.id, now, outside=post.details.skill)
        status = self._requests.existing_status(post.id, actor.account_id)
        if status is JoinRequestStatus.REJECTED:
            raise ReapplicationDenied("You cannot reapply after rejection.")
        if status is not None:
            raise RequestExists("You already have a request for this post.")
        profile = self._accounts.get_profile(actor.account_id)
        if profile is None or profile.skill_level is None:
            raise Forbidden("A player profile with a skill level is required.")
        details = validate_join(post, profile.skill_level, group_size, low, high, message)
        self._requests.insert(post.id, actor.account_id, details, now)
        return self._requests.list_owned(actor.account_id, post.id, now)[0], now

    def list_owned(
        self,
        actor: Actor,
        post_id: int | None,
    ) -> tuple[list[JoinRequest], datetime]:
        self._access.require_role(actor, Role.PLAYER)
        now = self._clock.now()
        return self._requests.list_owned(actor.account_id, post_id, now), now

    def list_for_host(
        self,
        actor: Actor,
        post_id: int,
    ) -> tuple[PostRecord, list[JoinRequest], datetime]:
        post = self._host_post(actor, post_id)
        now = self._clock.now()
        self._sync_pending(post, now)
        return post, self._requests.list_for_post(post.id, now), now

    def decide(
        self,
        actor: Actor,
        post_id: int,
        request_id: int,
        *,
        approve: bool,
    ) -> tuple[JoinRequest, datetime]:
        post = self._host_post(actor, post_id)
        now = self._clock.now()
        self._sync_pending(post, now)
        request = self._decision_request(post.id, request_id, now)
        # Read after invalidation and after acquiring the post lock. Retried or losing
        # decisions return the saved outcome and never change the count.
        if request.status is not JoinRequestStatus.PENDING:
            return request, now
        if approve:
            self._approve(post, request, now)
        else:
            self._requests.decide(request.id, JoinRequestStatus.REJECTED, now)
        return self._decision_request(post.id, request_id, now), now

    def _approve(self, post: PostRecord, request: JoinRequest, now: datetime) -> None:
        group_size = request.details.group_size
        if group_size > post.remaining:
            raise InsufficientPlaces("There are not enough places for this group.")
        approved = post.approved_headcount + group_size
        self._requests.decide(request.id, JoinRequestStatus.APPROVED, now)
        self._posts.set_approved_headcount(post.id, approved)
        if post.booking_headcount is not None:
            self._posts.raise_booking_headcount(
                post.claim.id, post.details.host_group_headcount + approved
            )
        if group_size == post.remaining:
            self._posts.invalidate_pending(post.id, now, outside=None)

    def _sync_pending(self, post: PostRecord, now: datetime) -> None:
        accepting = post_state(post, now).recruitment is RecruitmentStatus.RECRUITING
        self._posts.invalidate_pending(
            post.id, now, outside=post.details.skill if accepting else None
        )

    def _locked_post(self, post_id: int) -> PostRecord:
        post = self._posts.get(post_id) if self._transaction.lock_post(post_id) else None
        if post is None:
            raise NotFound("Post not found.")
        return post

    def _host_post(self, actor: Actor, post_id: int) -> PostRecord:
        self._access.require_role(actor, Role.PLAYER)
        post = self._locked_post(post_id)
        self._access.require_owner(actor, post.host_id)
        return post

    def _decision_request(self, post_id: int, request_id: int, now: datetime) -> JoinRequest:
        request = self._requests.get_for_decision(post_id, request_id, now)
        if request is None:
            raise NotFound("Join request not found.")
        return request
