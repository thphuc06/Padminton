"""UnitOfWork: the row locks of PA3 Section 4.2.5 on the request's transaction.

begin/commit/rollback: every request already runs in one transaction (get_connection in
database.py). It commits when the handler returns and rolls back when it raises, including
a DomainError, so a failed business operation leaves no partial change.

Locks are taken only where a count or state is shared (PA3 Section 4.2.6). Global lock order:
Venue -> Account -> Post -> Claim -> Requests (by id). Never take an earlier lock after a later
one. Overlapping court claims need no lock: ex_court_claims_no_overlap rejects them (ADR-003).
Add lock_post, lock_claim and lock_request here with the features that need them.
"""

from typing import Literal
from uuid import UUID

from sqlalchemy import Connection, text

VenueLockMode = Literal["share", "update"]

_LOCK_VENUE = {
    "share": text("select id from public.venues where id = 1 for share"),
    "update": text("select id from public.venues where id = 1 for update"),
}


class UnitOfWork:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def lock_venue(self, mode: VenueLockMode) -> None:
        """Lock the single venues row.

        "update" when operating hours or a court status change; "share" when a claim is created
        or confirmed, so a configuration change and a new claim never both commit on stale data
        (FR-26, BR-14).
        """
        self._connection.execute(_LOCK_VENUE[mode])

    def lock_account(self, account_id: UUID) -> None:
        """Lock a profile row, e.g. the host before counting valid holds (L, BR-09)."""
        self._connection.execute(
            text("select id from public.user_profiles where id = :id for update"),
            {"id": account_id},
        )
