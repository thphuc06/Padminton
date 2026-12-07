"""UnitOfWork: the row locks of PA3 Section 4.2.5 on the request's transaction.

begin/commit/rollback: every request already runs in one transaction (get_connection in
database.py). It commits before the response is sent and rolls back when the handler raises,
including a DomainError, so a failed business operation leaves no partial change.

Locks are taken only where a count or state is shared (PA3 Section 4.2.6). Global lock order:
Venue -> Account -> Post -> Claim -> Requests (by id). Taking an earlier lock after a later one,
or upgrading the venue lock from share to update, raises LockOrderError, so a deadlock-prone
order fails in the first test that runs it instead of under load. Overlapping court claims need
no extra lock: ex_court_claims_no_overlap rejects them (ADR-003).

Use one UnitOfWork per request (FastAPI caches the dependency), so every service of the request
sees the same lock order.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from enum import IntEnum
from uuid import UUID

from sqlalchemy import Connection, text

from app.services.ports import VenueLockMode


class LockOrderError(RuntimeError):
    """A lock was requested after a lock that comes later in the global order."""


class _Rank(IntEnum):
    VENUE = 1
    ACCOUNT = 2
    POST = 3
    CLAIM = 4


_LOCK_VENUE = {
    "share": text("select id from public.venues where id = 1 for share"),
    "update": text("select id from public.venues where id = 1 for update"),
}
_LOCK_ACCOUNT = text("select id from public.user_profiles where id = :id for update")
_LOCK_POST = text("select id from public.recruitment_posts where id = :id for update")
_LOCK_CLAIM = text("select id from public.court_claims where id = :id for update")


class UnitOfWork:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection
        self._highest = 0
        self._venue_mode: VenueLockMode | None = None

    def _enter(self, rank: _Rank) -> None:
        if rank < self._highest:
            raise LockOrderError(
                f"{rank.name} lock requested after {_Rank(self._highest).name}; "
                "order: Venue -> Account -> Post -> Claim -> Requests"
            )
        self._highest = rank

    @property
    def venue_locked(self) -> bool:
        return self._venue_mode is not None

    def lock_venue(self, mode: VenueLockMode) -> None:
        """Lock the single venues row.

        "update" when operating hours or a court status change; "share" when a claim is created
        or confirmed, so a configuration change and a new claim never both commit on stale data
        (FR-26, BR-14).

        A share lock is never upgraded: two transactions that both hold "share" and then ask
        for "update" wait for each other (deadlock). A transaction that changes the
        configuration takes "update" first; "share" after "update" adds nothing and is allowed.
        """
        if mode == "update" and self._venue_mode == "share":
            raise LockOrderError("venue share lock upgraded to update; take update first")
        self._enter(_Rank.VENUE)
        self._connection.execute(_LOCK_VENUE[mode])
        if self._venue_mode != "update":
            self._venue_mode = mode

    def lock_account(self, account_id: UUID) -> None:
        """Lock a profile row, e.g. the host before counting valid holds (L, BR-09)."""
        self._enter(_Rank.ACCOUNT)
        self._connection.execute(_LOCK_ACCOUNT, {"id": account_id})

    def lock_post(self, post_id: int) -> bool:
        """Lock a recruitment post (its q, r and edits, BR-12, BR-22); False if it does not exist.

        Concurrent approvals and edits of one post wait for each other and then read the
        committed values (PA3 Figure 4.4d).
        """
        self._enter(_Rank.POST)
        return self._connection.execute(_LOCK_POST, {"id": post_id}).first() is not None

    def lock_claim(self, claim_id: int) -> None:
        self._enter(_Rank.CLAIM)
        self._connection.execute(_LOCK_CLAIM, {"id": claim_id})

    @contextmanager
    def savepoint(self) -> Iterator[None]:
        with self._connection.begin_nested():
            yield
