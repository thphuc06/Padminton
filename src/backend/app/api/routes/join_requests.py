"""UC-10 submission and UC-11 review, scoped to the requester or the post's host."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import (
    CurrentActor,
    DbConnection,
    get_access_policy,
    get_account_repository,
    get_unit_of_work,
)
from app.core.clock import Clock, get_clock
from app.domain.access_policy import AccessPolicy
from app.domain.enums import JoinRequestStatus, SkillLevel
from app.domain.join_request import JoinRequest, visible_status
from app.domain.recruitment import PostCourtStatus, PostRecord, RecruitmentStatus, post_state
from app.domain.timezone import BUSINESS_TZ
from app.repositories.accounts import SqlAccountRepository
from app.repositories.join_requests import SqlJoinRequestRepository
from app.repositories.posts import SqlPostRepository
from app.repositories.unit_of_work import UnitOfWork
from app.services.join_request_service import JoinRequestService


def _private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(tags=["join requests"], dependencies=[Depends(_private_response)])
ResourceId = Annotated[int, Path(ge=1, le=2**63 - 1)]
Skill = Annotated[int, Field(strict=True, ge=1, le=5)]


def get_join_service(
    connection: DbConnection,
    accounts: Annotated[SqlAccountRepository, Depends(get_account_repository)],
    transaction: Annotated[UnitOfWork, Depends(get_unit_of_work)],
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> JoinRequestService:
    return JoinRequestService(
        SqlJoinRequestRepository(connection),
        SqlPostRepository(connection),
        accounts,
        transaction,
        access,
        clock,
    )


JoinServiceDep = Annotated[JoinRequestService, Depends(get_join_service)]


class JoinRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_size: Annotated[int, Field(strict=True, ge=1, le=32767)]
    group_skill_min: Skill | None = None
    group_skill_max: Skill | None = None
    message: str | None = None


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]


class JoinPostOut(BaseModel):
    id: int
    title: str
    host_name: str
    court_name: str
    start: datetime
    end: datetime
    court_status: PostCourtStatus
    recruitment_status: RecruitmentStatus
    hold_expires_at: datetime | None
    planned_total: int
    approved_headcount: int
    remaining: int

    @classmethod
    def of(cls, post: PostRecord, now: datetime) -> "JoinPostOut":
        state = post_state(post, now)
        return cls(
            id=post.id,
            title=post.details.title,
            host_name=post.host_name,
            court_name=post.court_name,
            start=post.claim.start.astimezone(BUSINESS_TZ),
            end=post.claim.end.astimezone(BUSINESS_TZ),
            court_status=state.court,
            recruitment_status=state.recruitment,
            hold_expires_at=post.claim.expires_at.astimezone(BUSINESS_TZ)
            if post.claim.expires_at is not None
            else None,
            planned_total=post.planned_total,
            approved_headcount=post.approved_headcount,
            remaining=post.remaining,
        )


class JoinRequestOut(BaseModel):
    id: int
    post: JoinPostOut
    requester_name: str
    group_size: int
    skill_snapshot: SkillLevel
    group_skill_min: SkillLevel
    group_skill_max: SkillLevel
    message: str | None
    status: JoinRequestStatus
    created_at: datetime
    decided_at: datetime | None
    contact_phone: str | None

    @classmethod
    def of(cls, request: JoinRequest, now: datetime) -> "JoinRequestOut":
        return cls(
            id=request.id,
            post=JoinPostOut.of(request.post, now),
            requester_name=request.requester_name,
            group_size=request.details.group_size,
            skill_snapshot=request.details.skill_snapshot,
            group_skill_min=request.details.group_skill.low,
            group_skill_max=request.details.group_skill.high,
            message=request.details.message,
            status=visible_status(request, now),
            created_at=request.created_at.astimezone(BUSINESS_TZ),
            decided_at=request.decided_at.astimezone(BUSINESS_TZ) if request.decided_at else None,
            contact_phone=request.contact_phone,
        )


class MyRequestsOut(BaseModel):
    requests: list[JoinRequestOut]
    server_time: datetime


class HostRequestsOut(MyRequestsOut):
    post: JoinPostOut


@router.get("/me/join-requests")
def my_requests(
    actor: CurrentActor,
    service: JoinServiceDep,
    post_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
) -> MyRequestsOut:
    requests, now = service.list_owned(actor, post_id)
    return MyRequestsOut(
        requests=[JoinRequestOut.of(request, now) for request in requests],
        server_time=now.astimezone(BUSINESS_TZ),
    )


@router.post("/posts/{post_id}/join-requests", status_code=201)
def submit_request(
    actor: CurrentActor,
    service: JoinServiceDep,
    post_id: ResourceId,
    body: JoinRequestIn,
) -> JoinRequestOut:
    request, now = service.submit(
        actor,
        post_id,
        body.group_size,
        SkillLevel(body.group_skill_min) if body.group_skill_min is not None else None,
        SkillLevel(body.group_skill_max) if body.group_skill_max is not None else None,
        body.message,
    )
    return JoinRequestOut.of(request, now)


@router.get("/posts/{post_id}/join-requests")
def list_post_requests(
    actor: CurrentActor,
    service: JoinServiceDep,
    post_id: ResourceId,
) -> HostRequestsOut:
    post, requests, now = service.list_for_host(actor, post_id)
    return HostRequestsOut(
        post=JoinPostOut.of(post, now),
        requests=[JoinRequestOut.of(request, now) for request in requests],
        server_time=now.astimezone(BUSINESS_TZ),
    )


@router.post("/posts/{post_id}/join-requests/{request_id}/decision")
def decide_request(
    actor: CurrentActor,
    service: JoinServiceDep,
    post_id: ResourceId,
    request_id: ResourceId,
    body: DecisionIn,
) -> JoinRequestOut:
    request, now = service.decide(actor, post_id, request_id, approve=body.decision == "approve")
    return JoinRequestOut.of(request, now)
