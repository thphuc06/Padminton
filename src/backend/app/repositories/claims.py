"""SQL over court_claims (PA3 Section 5.2.2).

list_occupancies serves the public schedule (query Q1/Q2 of PA3 Section 5.3.2). It selects only
what a slot label needs: owner_id and the booking/customer tables are never read here, so the
public schedule cannot disclose who holds a slot (BR-16, NFR-15). Expired holds and soft locks
that are still stored as active are filtered by server time in the domain (ADR-004).
"""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import Connection, text

from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.interval import CourtInterval
from app.domain.schedule import CourtOccupancy

_SELECT_OCCUPANCIES = text(
    "select court_id, kind, status, lower(period) as start_at, upper(period) as end_at,"
    "       expires_at"
    " from public.court_claims"
    " where status = 'active'"
    # The array is typed as court_id is (bigint), whatever psycopg infers from the Python list.
    # The period test is the index condition on ex_court_claims_no_overlap (NFR-01).
    "   and court_id = any(cast(:court_ids as bigint[]))"
    "   and period && tstzrange(:start, :end, '[)')"
)


class SqlClaimRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def list_occupancies(
        self, court_ids: Sequence[int], start: datetime, end: datetime
    ) -> list[CourtOccupancy]:
        rows = self._connection.execute(
            _SELECT_OCCUPANCIES, {"court_ids": list(court_ids), "start": start, "end": end}
        )
        return [
            CourtOccupancy(
                court_id=row.court_id,
                kind=ClaimKind(row.kind),
                status=ClaimStatus(row.status),
                start=row.start_at,
                end=row.end_at,
                expires_at=row.expires_at,
            )
            for row in rows
        ]

    def has_overlap(
        self, interval: CourtInterval, now: datetime, *, excluding: int | None = None
    ) -> bool:
        return self._connection.execute(
            text("""
                select exists (
                    select 1 from public.court_claims
                    where court_id = :court and status = 'active'
                      and period && tstzrange(:start, :end, '[)')
                      and (expires_at is null or expires_at > :now)
                      and id is distinct from cast(:excluding as bigint)
                )
                """),
            {
                "court": interval.court_id,
                "start": interval.start,
                "end": interval.end,
                "now": now,
                "excluding": excluding,
            },
        ).scalar_one()

    def expire_stale_claims(self, interval: CourtInterval, now: datetime) -> None:
        self._connection.execute(
            text("""
                with stale as (
                    select id from public.court_claims
                    where court_id = :court and status = 'active'
                      and period && tstzrange(:start, :end, '[)')
                      and expires_at <= :now
                    order by id for update
                )
                update public.court_claims c set status = 'expired'
                from stale where c.id = stale.id
                """),
            {"court": interval.court_id, "start": interval.start, "end": interval.end, "now": now},
        )
