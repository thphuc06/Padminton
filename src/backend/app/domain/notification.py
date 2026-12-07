"""The recipient's in-app notifications and live hold warnings (UC-16)."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class NotificationKind(StrEnum):
    REQUEST_APPROVED = "request_approved"
    REQUEST_REJECTED = "request_rejected"
    BOOKING_CONFIRMED = "booking_confirmed"


@dataclass(frozen=True)
class Notification:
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


@dataclass(frozen=True)
class HoldWarning:
    post_id: int
    post_title: str
    expires_at: datetime
