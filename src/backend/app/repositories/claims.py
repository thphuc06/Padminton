"""SQL over court_claims (PA3 Section 5.2.2).

list_occupancies serves the public schedule (query Q1/Q2 of PA3 Section 5.3.2). It selects only
what a slot label needs: owner_id and the booking/customer tables are never read here, so the
public schedule cannot disclose who holds a slot (BR-16, NFR-15). Expired holds and soft locks
that are still stored as active are filtered by server time in the domain (ADR-004).

expire_stale, insert and count_valid_holds are the write side used by ClaimService (Court
Claims). Overlap is decided by the exclusion constraint ex_court_claims_no_overlap (ADR-003).
"""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, text

from app.domain.claims import NewClaim
from app.domain.enums import ClaimKind, ClaimStatus
from app.domain.schedule import CourtOccupancy
from app.services.ports import ClaimOverlap

OVERLAP_CONSTRAINT = "ex_court_claims_no_overlap"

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

# ADR-004: no background job. A hold or soft lock whose expiry has passed stops blocking at
# once on reads; before a write on the same interval it is materialised as expired, because the
# exclusion constraint only looks at the stored status.
_EXPIRE_STALE = text(
    "update public.court_claims set status = 'expired'"
    " where court_id = :court_id"
    "   and status = 'active'"
    "   and kind in ('temporary_hold', 'soft_lock')"
    "   and expires_at <= :now"
    "   and period && tstzrange(:start, :end, '[)')"
)

_INSERT = text(
    "insert into public.court_claims"
    " (court_id, owner_id, period, kind, status, expires_at, created_at)"
    " values (:court_id, :owner_id, tstzrange(:start, :end, '[)'), :kind, 'active',"
    "         :expires_at, :created_at)"
    # A speculative insert lets competing writers wait without both holding conflicting rows.
    " on conflict on constraint ex_court_claims_no_overlap do nothing"
    " returning id"
)

# BR-07: a hold is valid while server time < its deadline. A converted hold is a booking
# (kind = 'booking') and no longer counts towards L (BR-09).
_COUNT_VALID_HOLDS = text(
    "select count(*) from public.court_claims"
    " where owner_id = :owner_id"
    "   and kind = 'temporary_hold'"
    "   and status = 'active'"
    "   and expires_at > :now"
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

    def expire_stale(self, court_id: int, start: datetime, end: datetime, now: datetime) -> int:
        result = self._connection.execute(
            _EXPIRE_STALE, {"court_id": court_id, "start": start, "end": end, "now": now}
        )
        return result.rowcount

    def insert(self, claim: NewClaim) -> int:
        params = {
            "court_id": claim.court_id,
            "owner_id": claim.owner_id,
            "start": claim.interval.start,
            "end": claim.interval.end,
            "kind": claim.kind.value,
            "expires_at": claim.expires_at,
            "created_at": claim.created_at,
        }
        # Isolate other constraint failures while mapping only an occupancy conflict to 409.
        with self._connection.begin_nested():
            claim_id = self._connection.execute(_INSERT, params).scalar_one_or_none()
        if claim_id is None:
            raise ClaimOverlap(OVERLAP_CONSTRAINT)
        return claim_id

    def convert_to_booking(self, claim_id: int, kind: ClaimKind, now: datetime) -> bool:
        result = self._connection.execute(
            text(
                "update public.court_claims set kind = 'booking', expires_at = null"
                " where id = :id and kind = :kind and status = 'active' and expires_at > :now"
            ),
            {"id": claim_id, "kind": kind.value, "now": now},
        )
        return result.rowcount == 1

    def release_soft_lock(self, claim_id: int, now: datetime) -> None:
        self._connection.execute(
            text(
                "update public.court_claims set status ="
                " case when expires_at <= :now then 'expired' else 'released' end"
                " where id = :id and kind = 'soft_lock' and status = 'active'"
            ),
            {"id": claim_id, "now": now},
        )

    def cancel_booking(self, claim_id: int) -> None:
        self._connection.execute(
            text(
                "update public.court_claims set status = 'canceled'"
                " where id = :id and kind = 'booking' and status = 'active'"
            ),
            {"id": claim_id},
        )

    def count_valid_holds(self, owner_id: UUID, now: datetime) -> int:
        return self._connection.execute(
            _COUNT_VALID_HOLDS, {"owner_id": owner_id, "now": now}
        ).scalar_one()
