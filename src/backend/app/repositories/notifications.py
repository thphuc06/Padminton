"""Recipient-scoped queries for UC-16, over the F10 event records and current court claims."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, Row, text

from app.domain.notification import HoldWarning, Notification, NotificationKind

_SUMMARY = """
select n.id, n.type, n.created_at, n.read_at, p.id as post_id, p.title as post_title,
       j.group_size, n.booking_claim_id, court.name as court_name,
       lower(c.period) as start_at, upper(c.period) as end_at
from public.notifications n
left join public.join_requests j on j.id = n.join_request_id
left join public.recruitment_posts p on p.id = j.post_id
join public.court_claims c on c.id = coalesce(n.booking_claim_id, p.claim_id)
join public.courts court on court.id = c.court_id
where n.recipient_id = :recipient
"""
_LIST = text(_SUMMARY + " order by n.created_at desc, n.id desc")
_GET = text(_SUMMARY + " and n.id = :id")
_MARK_READ = text("""
update public.notifications
set read_at = coalesce(read_at, :now)
where id = :id and recipient_id = :recipient
returning id
""")

_WARNINGS = text("""
select p.id, p.title, c.expires_at
from public.recruitment_posts p
join public.court_claims c on c.id = p.claim_id
where c.owner_id = :host
  and c.kind = 'temporary_hold'
  and c.status = 'active'
  and c.expires_at > :now
  and c.expires_at <= :until
order by c.expires_at, p.id
""")


def _item(row: Row) -> Notification:
    return Notification(
        id=row.id,
        kind=NotificationKind(row.type),
        created_at=row.created_at,
        read_at=row.read_at,
        post_id=row.post_id,
        post_title=row.post_title,
        group_size=row.group_size,
        booking_id=row.booking_claim_id,
        court_name=row.court_name,
        start=row.start_at,
        end=row.end_at,
    )


class SqlNotificationRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def list_for(self, recipient: UUID) -> list[Notification]:
        return [_item(row) for row in self._connection.execute(_LIST, {"recipient": recipient})]

    def mark_read(
        self,
        recipient: UUID,
        notification_id: int,
        now: datetime,
    ) -> Notification | None:
        params = {"recipient": recipient, "id": notification_id, "now": now}
        changed = self._connection.execute(_MARK_READ, params).scalar_one_or_none()
        if changed is None:
            return None
        return _item(self._connection.execute(_GET, params).one())

    def holds_expiring_between(
        self,
        host: UUID,
        now: datetime,
        until: datetime,
    ) -> list[HoldWarning]:
        return [
            HoldWarning(post_id=row.id, post_title=row.title, expires_at=row.expires_at)
            for row in self._connection.execute(
                _WARNINGS, {"host": host, "now": now, "until": until}
            )
        ]
