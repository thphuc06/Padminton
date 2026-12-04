"""Atomic booking operations on PA3's court_claims, soft_locks and bookings tables."""

from datetime import datetime
from uuid import UUID

from psycopg.errors import UniqueViolation
from sqlalchemy import Connection, Row, text
from sqlalchemy.exc import IntegrityError

from app.domain.booking import Booking, LockOperation, SoftLock
from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.interval import CourtInterval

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

_INSERT_CLAIM = text("""
insert into public.court_claims (court_id, owner_id, period, kind, expires_at, created_at)
values (:court, :owner, tstzrange(:start, :end, '[)'), 'soft_lock', :expires, :now)
on conflict on constraint ex_court_claims_no_overlap do nothing
returning id
""")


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

    def find_lock(self, operation_id: UUID, *, for_update: bool = False) -> SoftLock | None:
        query = _FIND_LOCK + (" for update of c" if for_update else "")
        row = self._connection.execute(text(query), {"operation_id": operation_id}).one_or_none()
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

    def create_direct_lock(
        self,
        owner_id: UUID,
        operation_id: UUID,
        interval: CourtInterval,
        now: datetime,
        expires_at: datetime,
    ) -> int | None:
        # If a replay wins under a different interval, discard our claim with the savepoint.
        try:
            with self._connection.begin_nested():
                claim_id = self._connection.execute(
                    _INSERT_CLAIM,
                    {
                        "court": interval.court_id,
                        "owner": owner_id,
                        "start": interval.start,
                        "end": interval.end,
                        "expires": expires_at,
                        "now": now,
                    },
                ).scalar_one_or_none()
                if claim_id is None:
                    return None
                self._connection.execute(
                    text(
                        "insert into public.soft_locks (claim_id, operation_id, operation)"
                        " values (:id, :operation, 'direct_booking')"
                    ),
                    {"id": claim_id, "operation": operation_id},
                )
                return claim_id
        except IntegrityError as exc:
            if (
                isinstance(exc.orig, UniqueViolation)
                and exc.orig.diag.constraint_name == "soft_locks_operation_id_key"
            ):
                return None
            raise

    def release(self, lock_id: int, now: datetime) -> None:
        self._connection.execute(
            text(
                "update public.court_claims set status ="
                " case when expires_at <= :now then 'expired' else 'released' end where id = :id"
            ),
            {"id": lock_id, "now": now},
        )

    def confirm(self, lock: SoftLock, headcount: int, total: int, now: datetime) -> Booking:
        values = {"id": lock.id, "headcount": headcount, "total": total, "now": now}
        self._connection.execute(
            text(
                "update public.court_claims set kind = 'booking', expires_at = null where id = :id"
            ),
            values,
        )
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
