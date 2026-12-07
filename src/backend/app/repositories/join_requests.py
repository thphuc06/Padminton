"""Join request persistence (PA3 5.2.3). Request writes run under the parent post lock."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, Row, text

from app.domain.enums import JoinRequestStatus, SkillLevel
from app.domain.join_request import JoinDetails, JoinRequest
from app.domain.recruitment import SkillRange
from app.repositories.posts import POST_SELECT, post_from_row

_SELECT = """
select p.*, j.id as request_id, j.requester_id, j.group_size, j.skill_snapshot,
       j.group_skill_min, j.group_skill_max, j.message, j.status as request_status,
       j.created_at as requested_at, j.decided_at, player.display_name as requester_name,
       case when j.status = 'approved' and :now < p.start_at then {contact} end as contact_phone
from public.join_requests j
join ({posts}) p on p.id = j.post_id
join public.user_profiles player on player.id = j.requester_id
join public.user_profiles host on host.id = p.host_id
"""
_MINE = text(
    _SELECT.format(posts=POST_SELECT, contact="host.phone")
    + " where j.requester_id = :owner_id"
    + " and (cast(:post_id as bigint) is null or j.post_id = :post_id)"
    + " order by j.id desc"
)
_HOST = _SELECT.format(posts=POST_SELECT, contact="player.phone")
_FOR_POST = text(_HOST + " where j.post_id = :post_id order by j.created_at, j.id")
_FOR_DECISION = text(_HOST + " where j.post_id = :post_id and j.id = :request_id")

_INSERT = text("""
insert into public.join_requests
    (post_id, requester_id, group_size, skill_snapshot, group_skill_min, group_skill_max,
     message, created_at)
values
    (:post_id, :owner_id, :group_size, :snapshot, :skill_min, :skill_max, :message, :now)
""")

_DECIDE = text("""
update public.join_requests set status = :status, decided_at = :now
where id = :request_id and status = 'pending'
""")


def _request(row: Row) -> JoinRequest:
    return JoinRequest(
        id=row.request_id,
        post=post_from_row(row, ()),
        requester_id=row.requester_id,
        requester_name=row.requester_name,
        details=JoinDetails(
            row.group_size,
            SkillLevel(row.skill_snapshot),
            SkillRange(SkillLevel(row.group_skill_min), SkillLevel(row.group_skill_max)),
            row.message,
        ),
        status=JoinRequestStatus(row.request_status),
        created_at=row.requested_at,
        decided_at=row.decided_at,
        contact_phone=row.contact_phone,
    )


class SqlJoinRequestRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def existing_status(self, post_id: int, owner_id: UUID) -> JoinRequestStatus | None:
        status = self._connection.execute(
            text(
                "select status from public.join_requests"
                " where post_id = :post_id and requester_id = :owner_id and status <> 'invalid'"
            ),
            {"post_id": post_id, "owner_id": owner_id},
        ).scalar_one_or_none()
        return JoinRequestStatus(status) if status is not None else None

    def insert(self, post_id: int, owner_id: UUID, details: JoinDetails, now: datetime) -> None:
        self._connection.execute(
            _INSERT,
            {
                "post_id": post_id,
                "owner_id": owner_id,
                "group_size": details.group_size,
                "snapshot": int(details.skill_snapshot),
                "skill_min": int(details.group_skill.low),
                "skill_max": int(details.group_skill.high),
                "message": details.message,
                "now": now,
            },
        )

    def list_owned(
        self,
        owner_id: UUID,
        post_id: int | None,
        now: datetime,
    ) -> list[JoinRequest]:
        return [
            _request(row)
            for row in self._connection.execute(
                _MINE, {"owner_id": owner_id, "post_id": post_id, "now": now}
            )
        ]

    def list_for_post(self, post_id: int, now: datetime) -> list[JoinRequest]:
        return [
            _request(row)
            for row in self._connection.execute(_FOR_POST, {"post_id": post_id, "now": now})
        ]

    def get_for_decision(self, post_id: int, request_id: int, now: datetime) -> JoinRequest | None:
        row = self._connection.execute(
            _FOR_DECISION, {"post_id": post_id, "request_id": request_id, "now": now}
        ).one_or_none()
        return _request(row) if row is not None else None

    def decide(self, request_id: int, status: JoinRequestStatus, now: datetime) -> None:
        self._connection.execute(
            _DECIDE, {"request_id": request_id, "status": status.value, "now": now}
        )
