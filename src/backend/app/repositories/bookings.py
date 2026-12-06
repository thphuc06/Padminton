"""Atomic booking operations on PA3's court_claims, soft_locks and bookings tables."""

from datetime import datetime
from uuid import UUID

from psycopg.errors import UniqueViolation
from sqlalchemy import Connection, Row, text
from sqlalchemy.exc import IntegrityError

from app.domain.booking import Booking, LockOperation, SoftLock
from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.interval import CourtInterval
from app.services.ports import BookingAttemptExists

_FIND_LOCK = """
select c.id, c.court_id, c.owner_id, c.kind, c.status, c.expires_at,
       lower(c.period) as start_at, upper(c.period) as end_at, s.operation
from public.soft_locks s
join public.court_claims c on c.id = s.claim_id
where s.operation_id = :operation_id
"""

_BOOKINGS = """
select b.claim_id, c.court_id, courts.name as court_name, lower(c.period) as start_at,
       upper(c.period) as end_at, b.headcount, b.total_price, c.status,
       exists (select 1 from public.recruitment_posts p where p.claim_id = c.id)
           as from_recruitment
from public.bookings b
join public.court_claims c on c.id = b.claim_id
join public.courts on courts.id = c.court_id
"""


def _booking(row: Row) -> Booking:
    return Booking(
        row.claim_id,
        row.court_id,
        row.court_name,
        row.start_at,
        row.end_at,
        row.headcount,
        row.total_price,
        ClaimStatus(row.status),
        row.from_recruitment,
    )


class SqlBookingRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def find_lock(self, operation_id: UUID) -> SoftLock | None:
        row = self._connection.execute(
            text(_FIND_LOCK), {"operation_id": operation_id}
        ).one_or_none()
        if row is None:
            return None
        return SoftLock(
            row.id,
            operation_id,
            LockOperation(row.operation),
            row.owner_id,
            CourtInterval(row.court_id, row.start_at, row.end_at),
            ClaimKind(row.kind),
            ClaimStatus(row.status),
            row.expires_at,
        )

    def add_direct_lock(self, claim_id: int, operation_id: UUID) -> None:
        try:
            self._connection.execute(
                text(
                    "insert into public.soft_locks (claim_id, operation_id, operation)"
                    " values (:id, :operation, 'direct_booking')"
                ),
                {"id": claim_id, "operation": operation_id},
            )
        except IntegrityError as exc:
            if (
                isinstance(exc.orig, UniqueViolation)
                and exc.orig.diag.constraint_name == "soft_locks_operation_id_key"
            ):
                raise BookingAttemptExists() from None
            raise

    def confirm(self, lock: SoftLock, headcount: int, total: int, now: datetime) -> Booking:
        values = {"id": lock.id, "headcount": headcount, "total": total, "now": now}
        self._connection.execute(
            text(
                "insert into public.bookings"
                " (claim_id, source, headcount, total_price, confirmed_at)"
                " values (:id, 'web', :headcount, :total, :now)"
            ),
            values,
        )
        self._connection.execute(
            text("update public.soft_locks set converted_at = :now where claim_id = :id"), values
        )
        return _booking(
            self._connection.execute(text(_BOOKINGS + " where c.id = :id"), values).one()
        )

    def list_for_player(self, owner_id: UUID) -> list[Booking]:
        query = text(
            _BOOKINGS + " where c.owner_id = :owner and b.source = 'web'"
            " order by lower(c.period), c.id"
        )
        return [_booking(row) for row in self._connection.execute(query, {"owner": owner_id})]
