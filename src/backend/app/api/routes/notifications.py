"""Private in-app notifications and hold-expiry warnings (F10, UC-16)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel

from app.api.deps import CurrentActor, DbConnection, get_access_policy
from app.core.clock import Clock, get_clock
from app.domain.access_policy import AccessPolicy
from app.domain.notification import HoldWarning, Notification, NotificationKind
from app.domain.policy_parameters import PolicyParameters, get_policy_parameters
from app.domain.timezone import BUSINESS_TZ
from app.repositories.notifications import SqlNotificationRepository
from app.services.notification_service import NotificationService


def _private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/me/notifications", tags=["notifications"], dependencies=[Depends(_private_response)]
)


def get_notification_service(
    connection: DbConnection,
    access: Annotated[AccessPolicy, Depends(get_access_policy)],
    clock: Annotated[Clock, Depends(get_clock)],
    policy: Annotated[PolicyParameters, Depends(get_policy_parameters)],
) -> NotificationService:
    return NotificationService(SqlNotificationRepository(connection), access, clock, policy)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]


class NotificationOut(BaseModel):
    id: int
    kind: NotificationKind
    created_at: datetime
    read_at: datetime | None
    post_id: int | None
    post_title: str | None
    group_size: int | None
    booking_id: int | None
    court_name: str
    start: datetime
    end: datetime

    @classmethod
    def of(cls, notice: Notification) -> "NotificationOut":
        return cls(
            id=notice.id,
            kind=notice.kind,
            created_at=notice.created_at.astimezone(BUSINESS_TZ),
            read_at=notice.read_at.astimezone(BUSINESS_TZ) if notice.read_at else None,
            post_id=notice.post_id,
            post_title=notice.post_title,
            group_size=notice.group_size,
            booking_id=notice.booking_id,
            court_name=notice.court_name,
            start=notice.start.astimezone(BUSINESS_TZ),
            end=notice.end.astimezone(BUSINESS_TZ),
        )


class HoldWarningOut(BaseModel):
    post_id: int
    post_title: str
    expires_at: datetime

    @classmethod
    def of(cls, warning: HoldWarning) -> "HoldWarningOut":
        return cls(
            post_id=warning.post_id,
            post_title=warning.post_title,
            expires_at=warning.expires_at.astimezone(BUSINESS_TZ),
        )


class HoldWarningsOut(BaseModel):
    warnings: list[HoldWarningOut]
    server_time: datetime


@router.get("")
def list_notifications(
    actor: CurrentActor, service: NotificationServiceDep
) -> list[NotificationOut]:
    return [NotificationOut.of(item) for item in service.list_own(actor)]


@router.get("/hold-warnings")
def list_hold_warnings(actor: CurrentActor, service: NotificationServiceDep) -> HoldWarningsOut:
    warnings, now = service.hold_warnings(actor)
    return HoldWarningsOut(
        warnings=[HoldWarningOut.of(item) for item in warnings],
        server_time=now.astimezone(BUSINESS_TZ),
    )


@router.post("/{notification_id}/read")
def open_notification(
    notification_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    actor: CurrentActor,
    service: NotificationServiceDep,
) -> NotificationOut:
    return NotificationOut.of(service.open(actor, notification_id))
