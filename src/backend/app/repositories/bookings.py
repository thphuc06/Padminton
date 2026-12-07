"""Atomic booking operations on PA3's court_claims, soft_locks and bookings tables."""

from datetime import datetime
from uuid import UUID

from psycopg.errors import UniqueViolation
from sqlalchemy import Connection, Row, text
from sqlalchemy.exc import IntegrityError

from app.domain.booking import Booking, BookingSource, ExternalCustomer, LockOperation, SoftLock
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
       c.owner_id, b.source, b.confirmed_at, b.canceled_at, b.canceled_by, p.id as post_id,
       b.customer_name, b.customer_contact, owner.display_name as entered_by_name,
       canceler.display_name as canceled_by_name, owner.phone as owner_phone
from public.bookings b
join public.court_claims c on c.id = b.claim_id
join public.courts on courts.id = c.court_id
join public.user_profiles owner on owner.id = c.owner_id
left join public.user_profiles canceler on canceler.id = b.canceled_by
left join public.recruitment_posts p on p.claim_id = c.id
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
        row.owner_id,
        BookingSource(row.source),
        row.confirmed_at,
        row.canceled_at,
        row.canceled_by,
        row.post_id,
        row.customer_name,
        row.customer_contact,
        row.entered_by_name,
        row.canceled_by_name,
        row.owner_phone,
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

    def add_lock(self, claim_id: int, operation_id: UUID, operation: LockOperation) -> None:
        try:
            self._connection.execute(
                text(
                    "insert into public.soft_locks (claim_id, operation_id, operation)"
                    " values (:id, :operation_id, :operation)"
                ),
                {"id": claim_id, "operation_id": operation_id, "operation": operation.value},
            )
        except IntegrityError as exc:
            if (
                isinstance(exc.orig, UniqueViolation)
                and exc.orig.diag.constraint_name == "soft_locks_operation_id_key"
            ):
                raise BookingAttemptExists() from None
            raise

    def confirm(
        self,
        lock: SoftLock,
        headcount: int,
        total: int,
        now: datetime,
        customer: ExternalCustomer | None,
    ) -> Booking:
        values = {
            "id": lock.id,
            "headcount": headcount,
            "total": total,
            "now": now,
            "source": customer.source.value if customer else BookingSource.WEB.value,
            "name": customer.name if customer else None,
            "contact": customer.contact if customer else None,
        }
        self._connection.execute(
            text(
                "insert into public.bookings"
                " (claim_id, source, headcount, total_price, confirmed_at,"
                " customer_name, customer_contact)"
                " values (:id, :source, :headcount, :total, :now, :name, :contact)"
            ),
            values,
        )
        self._connection.execute(
            text("update public.soft_locks set converted_at = :now where claim_id = :id"), values
        )
        return _booking(
            self._connection.execute(text(_BOOKINGS + " where c.id = :id"), values).one()
        )

    def confirm_conversion(
        self, claim_id: int, headcount: int, total: int, now: datetime
    ) -> Booking:
        values = {"id": claim_id, "headcount": headcount, "total": total, "now": now}
        self._connection.execute(
            text(
                "insert into public.bookings"
                " (claim_id, source, headcount, total_price, confirmed_at)"
                " values (:id, 'web', :headcount, :total, :now)"
            ),
            values,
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

    def list_external(self, start: datetime, end: datetime) -> list[Booking]:
        query = text(
            _BOOKINGS + " where b.source <> 'web' and lower(c.period) between :start and :end"
            " order by c.court_id, lower(c.period), c.id"
        )
        return [
            _booking(row) for row in self._connection.execute(query, {"start": start, "end": end})
        ]

    def get_booking(self, booking_id: int) -> Booking | None:
        row = self._connection.execute(
            text(_BOOKINGS + " where c.id = :id"), {"id": booking_id}
        ).one_or_none()
        return _booking(row) if row is not None else None

    def cancel(self, booking_id: int, canceled_by: UUID, now: datetime) -> None:
        values = {"id": booking_id, "actor": canceled_by, "now": now}
        self._connection.execute(
            text(
                "update public.bookings set canceled_by = :actor, canceled_at = :now"
                " where claim_id = :id"
            ),
            values,
        )
