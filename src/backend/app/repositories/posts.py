"""SQL over recruitment_posts, post_images, join_requests and the linked booking (PA3 5.2.3).

A post stores its targets; host, court, interval and hold deadline are read from its claim, and
the court and recruitment statuses are derived from these facts by server time (PA3 Section
5.2.5), never stored. Only the host's display name is read from the profile: contact data never
leaves this module (BR-16, NFR-15).
"""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Connection, Row, text

from app.domain.enums import ClaimKind, ClaimStatus, JoinRequestStatus, SkillLevel
from app.domain.recruitment import (
    PostClaim,
    PostDetails,
    PostImage,
    PostRecord,
    SkillRange,
)
from app.services.ports import NewPostImage

POST_SELECT = (
    "select p.id, p.claim_id, p.title, p.description, p.skill_min, p.skill_max,"
    "       p.host_group_headcount, p.additional_places, p.approved_headcount,"
    "       p.created_at, p.updated_at,"
    "       c.court_id, co.name as court_name, c.owner_id as host_id,"
    "       u.display_name as host_name, c.kind, c.status,"
    "       lower(c.period) as start_at, upper(c.period) as end_at, c.expires_at,"
    "       b.headcount as booking_headcount"
    " from public.recruitment_posts p"
    " join public.court_claims c on c.id = p.claim_id"
    " join public.courts co on co.id = c.court_id"
    " join public.user_profiles u on u.id = c.owner_id"
    " left join public.bookings b on b.claim_id = c.id"
)
_SELECT_POST = text(POST_SELECT + " where p.id = :id")
_SELECT_HOST_POSTS = text(
    POST_SELECT + " where c.owner_id = :host_id order by lower(c.period) desc, p.id desc"
)
_SELECT_IMAGES = text(
    "select id, post_id, position, storage_path from public.post_images"
    " where post_id = any(cast(:post_ids as bigint[])) order by post_id, position"
)

_INSERT_POST = text(
    "insert into public.recruitment_posts"
    " (claim_id, title, description, skill_min, skill_max, host_group_headcount,"
    "  additional_places, approved_headcount, created_at)"
    " values (:claim_id, :title, :description, :skill_min, :skill_max, :host_group_headcount,"
    "         :additional_places, 0, :created_at)"
    " returning id"
)
_INSERT_IMAGE = text(
    "insert into public.post_images"
    " (post_id, position, storage_path, content_type, size_bytes, created_at)"
    " values (:post_id, :position, :path, :content_type, :size_bytes, :created_at)"
)
_UPDATE_DETAILS = text(
    "update public.recruitment_posts"
    " set title = :title, description = :description, skill_min = :skill_min,"
    "     skill_max = :skill_max, host_group_headcount = :host_group_headcount,"
    "     additional_places = :additional_places, updated_at = :updated_at"
    " where id = :id"
)
_DELETE_IMAGES = text(
    "delete from public.post_images"
    " where post_id = :post_id and id = any(cast(:ids as bigint[]))"
    " returning storage_path"
)
# BR-22: a Pending request no longer qualifies when its stored submission-time skill or its
# group skill range falls outside the new accepted range.
_INVALIDATE_OUTSIDE = text(
    "update public.join_requests set status = :invalid, decided_at = :decided_at"
    " where post_id = :post_id and status = :pending"
    "   and (skill_snapshot not between :low and :high"
    "        or group_skill_min < :low or group_skill_max > :high)"
)
# FR-46: a Full (or Closed) post accepts no request, so every Pending request becomes Invalid.
_INVALIDATE_ALL = text(
    "update public.join_requests set status = :invalid, decided_at = :decided_at"
    " where post_id = :post_id and status = :pending"
)
# BR-18: p = max(previous p, h + q); the court, time and agreed price stay unchanged.
_RAISE_HEADCOUNT = text(
    "update public.bookings set headcount = greatest(headcount, :headcount)"
    " where claim_id = :claim_id"
)


def _details_params(details: PostDetails) -> dict[str, object]:
    return {
        "title": details.title,
        "description": details.description,
        "skill_min": int(details.skill.low),
        "skill_max": int(details.skill.high),
        "host_group_headcount": details.host_group_headcount,
        "additional_places": details.additional_places,
    }


def post_from_row(row: Row, images: tuple[PostImage, ...]) -> PostRecord:
    return PostRecord(
        id=row.id,
        host_id=row.host_id,
        host_name=row.host_name,
        court_id=row.court_id,
        court_name=row.court_name,
        claim=PostClaim(
            id=row.claim_id,
            kind=ClaimKind(row.kind),
            status=ClaimStatus(row.status),
            start=row.start_at,
            end=row.end_at,
            expires_at=row.expires_at,
        ),
        details=PostDetails(
            title=row.title,
            description=row.description,
            skill=SkillRange(SkillLevel(row.skill_min), SkillLevel(row.skill_max)),
            host_group_headcount=row.host_group_headcount,
            additional_places=row.additional_places,
        ),
        approved_headcount=row.approved_headcount,
        booking_headcount=row.booking_headcount,
        images=images,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class SqlPostRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def _with_images(self, rows: Sequence[Row]) -> list[PostRecord]:
        if not rows:
            return []
        images: dict[int, list[PostImage]] = {row.id: [] for row in rows}
        for image in self._connection.execute(
            _SELECT_IMAGES, {"post_ids": [row.id for row in rows]}
        ):
            images[image.post_id].append(
                PostImage(id=image.id, position=image.position, path=image.storage_path)
            )
        return [post_from_row(row, tuple(images[row.id])) for row in rows]

    def insert_post(self, claim_id: int, details: PostDetails, created_at: datetime) -> int:
        return self._connection.execute(
            _INSERT_POST,
            {"claim_id": claim_id, "created_at": created_at, **_details_params(details)},
        ).scalar_one()

    def insert_images(
        self, post_id: int, images: Sequence[NewPostImage], created_at: datetime
    ) -> None:
        self._connection.execute(
            _INSERT_IMAGE,
            [
                {
                    "post_id": post_id,
                    "position": image.position,
                    "path": image.path,
                    "content_type": image.content_type,
                    "size_bytes": image.size_bytes,
                    "created_at": created_at,
                }
                for image in images
            ],
        )

    def get(self, post_id: int) -> PostRecord | None:
        row = self._connection.execute(_SELECT_POST, {"id": post_id}).one_or_none()
        if row is None:
            return None
        return self._with_images([row])[0]

    def list_by_host(self, host_id: UUID) -> list[PostRecord]:
        rows = self._connection.execute(_SELECT_HOST_POSTS, {"host_id": host_id}).all()
        return self._with_images(rows)

    def update_details(self, post_id: int, details: PostDetails, updated_at: datetime) -> None:
        self._connection.execute(
            _UPDATE_DETAILS, {"id": post_id, "updated_at": updated_at, **_details_params(details)}
        )

    def delete_images(self, post_id: int, image_ids: Sequence[int]) -> list[str]:
        rows = self._connection.execute(
            _DELETE_IMAGES, {"post_id": post_id, "ids": list(image_ids)}
        ).scalars()
        return list(rows)

    def invalidate_pending(
        self, post_id: int, decided_at: datetime, outside: SkillRange | None
    ) -> int:
        params: dict[str, object] = {
            "post_id": post_id,
            "decided_at": decided_at,
            "pending": JoinRequestStatus.PENDING.value,
            "invalid": JoinRequestStatus.INVALID.value,
        }
        if outside is None:
            return self._connection.execute(_INVALIDATE_ALL, params).rowcount
        params.update(low=int(outside.low), high=int(outside.high))
        return self._connection.execute(_INVALIDATE_OUTSIDE, params).rowcount

    def set_approved_headcount(self, post_id: int, count: int) -> None:
        self._connection.execute(
            text("update public.recruitment_posts set approved_headcount = :count where id = :id"),
            {"id": post_id, "count": count},
        )

    def raise_booking_headcount(self, claim_id: int, headcount: int) -> None:
        self._connection.execute(_RAISE_HEADCOUNT, {"claim_id": claim_id, "headcount": headcount})
